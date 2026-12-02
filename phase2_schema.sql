-- Phase 2: DDL + functions + procedures + triggers + sample data (MySQL 8)
DROP DATABASE IF EXISTS disaster_relief;
CREATE DATABASE disaster_relief;
USE disaster_relief;

CREATE TABLE donor (
  donor_id INT AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(60) NOT NULL,
  email VARCHAR(80) NOT NULL UNIQUE,
  phone VARCHAR(15),
  city VARCHAR(40)
);
CREATE TABLE campaign (
  campaign_id INT AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(80) NOT NULL,
  disaster_type VARCHAR(30) NOT NULL,
  location VARCHAR(60),
  start_date DATE NOT NULL,
  end_date DATE,
  target_amount DECIMAL(12,2) NOT NULL CHECK (target_amount > 0),
  status VARCHAR(10) DEFAULT 'Active'
);
CREATE TABLE donation (
  donation_id INT AUTO_INCREMENT PRIMARY KEY,
  donor_id INT NOT NULL,
  campaign_id INT NOT NULL,
  amount DECIMAL(12,2) NOT NULL,
  donation_date DATE NOT NULL,
  FOREIGN KEY (donor_id) REFERENCES donor(donor_id),
  FOREIGN KEY (campaign_id) REFERENCES campaign(campaign_id)
);
CREATE TABLE volunteer (
  volunteer_id INT AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(60) NOT NULL,
  email VARCHAR(80) NOT NULL UNIQUE,
  phone VARCHAR(15),
  city VARCHAR(40)
);
CREATE TABLE skill (
  skill_id INT AUTO_INCREMENT PRIMARY KEY,
  skill_name VARCHAR(40) NOT NULL UNIQUE
);
CREATE TABLE volunteer_skill (
  volunteer_id INT, skill_id INT,
  PRIMARY KEY (volunteer_id, skill_id),
  FOREIGN KEY (volunteer_id) REFERENCES volunteer(volunteer_id),
  FOREIGN KEY (skill_id) REFERENCES skill(skill_id)
);
CREATE TABLE relief_center (
  center_id INT AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(60) NOT NULL,
  city VARCHAR(40)
);
CREATE TABLE task (
  task_id INT AUTO_INCREMENT PRIMARY KEY,
  campaign_id INT NOT NULL,
  center_id INT NOT NULL,
  title VARCHAR(80) NOT NULL,
  start_dt DATETIME NOT NULL,
  end_dt DATETIME NOT NULL,
  CHECK (end_dt > start_dt),
  FOREIGN KEY (campaign_id) REFERENCES campaign(campaign_id),
  FOREIGN KEY (center_id) REFERENCES relief_center(center_id)
);
CREATE TABLE assignment (
  assignment_id INT AUTO_INCREMENT PRIMARY KEY,
  volunteer_id INT NOT NULL,
  task_id INT NOT NULL,
  UNIQUE (volunteer_id, task_id),
  FOREIGN KEY (volunteer_id) REFERENCES volunteer(volunteer_id),
  FOREIGN KEY (task_id) REFERENCES task(task_id)
);
CREATE TABLE supply_item (
  item_id INT AUTO_INCREMENT PRIMARY KEY,
  item_name VARCHAR(40) NOT NULL UNIQUE,
  unit VARCHAR(15)
);
CREATE TABLE inventory (
  center_id INT, item_id INT,
  quantity INT NOT NULL CHECK (quantity >= 0),
  PRIMARY KEY (center_id, item_id),
  FOREIGN KEY (center_id) REFERENCES relief_center(center_id),
  FOREIGN KEY (item_id) REFERENCES supply_item(item_id)
);
CREATE TABLE beneficiary (
  beneficiary_id INT AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(60) NOT NULL,
  family_size INT CHECK (family_size > 0),
  city VARCHAR(40)
);
CREATE TABLE distribution (
  dist_id INT AUTO_INCREMENT PRIMARY KEY,
  center_id INT NOT NULL, item_id INT NOT NULL,
  campaign_id INT NOT NULL, beneficiary_id INT NOT NULL,
  quantity INT NOT NULL,
  dist_date DATE NOT NULL,
  FOREIGN KEY (center_id, item_id) REFERENCES inventory(center_id, item_id),
  FOREIGN KEY (campaign_id) REFERENCES campaign(campaign_id),
  FOREIGN KEY (beneficiary_id) REFERENCES beneficiary(beneficiary_id)
);
CREATE TABLE users (
  user_id INT AUTO_INCREMENT PRIMARY KEY,
  username VARCHAR(30) NOT NULL UNIQUE,
  password_hash CHAR(64) NOT NULL,
  role ENUM('admin','coordinator','volunteer','donor') NOT NULL,
  ref_id INT            -- donor_id or volunteer_id (NULL for staff)
);

-- ---------- FUNCTIONS ----------
DELIMITER //
CREATE FUNCTION fn_campaign_total(p_cid INT) RETURNS DECIMAL(12,2)
READS SQL DATA
BEGIN
  DECLARE total DECIMAL(12,2);
  SELECT IFNULL(SUM(amount),0) INTO total FROM donation WHERE campaign_id = p_cid;
  RETURN total;
END //

CREATE FUNCTION fn_volunteer_hours(p_vid INT) RETURNS DECIMAL(8,2)
READS SQL DATA
BEGIN
  DECLARE hrs DECIMAL(8,2);
  SELECT IFNULL(SUM(TIMESTAMPDIFF(MINUTE, t.start_dt, t.end_dt))/60,0) INTO hrs
  FROM assignment a JOIN task t ON a.task_id = t.task_id
  WHERE a.volunteer_id = p_vid;
  RETURN hrs;
END //

-- ---------- PROCEDURES ----------
CREATE PROCEDURE sp_add_donation(IN p_did INT, IN p_cid INT, IN p_amt DECIMAL(12,2))
BEGIN
  -- transaction: if trigger rejects the row, everything is rolled back
  DECLARE EXIT HANDLER FOR SQLEXCEPTION
  BEGIN ROLLBACK; RESIGNAL; END;
  START TRANSACTION;
  INSERT INTO donation(donor_id, campaign_id, amount, donation_date)
  VALUES (p_did, p_cid, p_amt, CURDATE());
  COMMIT;
END //

CREATE PROCEDURE sp_distribute(IN p_center INT, IN p_item INT, IN p_camp INT,
                               IN p_ben INT, IN p_qty INT)
BEGIN
  DECLARE EXIT HANDLER FOR SQLEXCEPTION
  BEGIN ROLLBACK; RESIGNAL; END;
  START TRANSACTION;
  INSERT INTO distribution(center_id,item_id,campaign_id,beneficiary_id,quantity,dist_date)
  VALUES (p_center,p_item,p_camp,p_ben,p_qty,CURDATE());
  COMMIT;
END //

-- ---------- TRIGGERS ----------
CREATE TRIGGER trg_donation_check BEFORE INSERT ON donation
FOR EACH ROW
BEGIN
  IF NEW.amount <= 0 THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Donation amount must be greater than 0';
  END IF;
END //

CREATE TRIGGER trg_assignment_overlap BEFORE INSERT ON assignment
FOR EACH ROW
BEGIN
  DECLARE n INT;
  DECLARE new_start DATETIME;
  DECLARE new_end DATETIME;
  SELECT start_dt, end_dt INTO new_start, new_end FROM task WHERE task_id = NEW.task_id;
  SELECT COUNT(*) INTO n FROM assignment a JOIN task t ON a.task_id = t.task_id
  WHERE a.volunteer_id = NEW.volunteer_id
    AND t.start_dt < new_end AND t.end_dt > new_start;
  IF n > 0 THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Volunteer already has an overlapping task';
  END IF;
END //

CREATE TRIGGER trg_distribution_check BEFORE INSERT ON distribution
FOR EACH ROW
BEGIN
  DECLARE stock INT;
  IF NEW.quantity <= 0 THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Quantity must be greater than 0';
  END IF;
  SELECT quantity INTO stock FROM inventory
  WHERE center_id = NEW.center_id AND item_id = NEW.item_id;
  IF stock IS NULL OR NEW.quantity > stock THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Not enough stock at this center';
  END IF;
END //

CREATE TRIGGER trg_distribution_stock AFTER INSERT ON distribution
FOR EACH ROW
BEGIN
  UPDATE inventory SET quantity = quantity - NEW.quantity
  WHERE center_id = NEW.center_id AND item_id = NEW.item_id;
END //
DELIMITER ;

-- ---------- SAMPLE DATA (Sep - Nov 2026) ----------
INSERT INTO donor(name,email,phone,city) VALUES
('Rahul Sharma','rahul@mail.com','9810000001','Delhi'),
('Priya Singh','priya@mail.com','9810000002','Mumbai'),
('Amit Verma','amit@mail.com','9810000003','Delhi'),
('Neha Gupta','neha@mail.com','9810000004','Pune'),
('Karan Mehta','karan@mail.com','9810000005','Jaipur'),
('Sneha Reddy','sneha@mail.com','9810000006','Hyderabad'),
('Vikram Joshi','vikram@mail.com','9810000007','Lucknow'),
('Anjali Nair','anjali@mail.com','9810000008','Kochi'),
('Rohit Das','rohit@mail.com','9810000009','Kolkata'),
('Pooja Iyer','pooja@mail.com','9810000010','Chennai');

INSERT INTO campaign(name,disaster_type,location,start_date,end_date,target_amount,status) VALUES
('Assam Flood Relief','Flood','Assam','2026-09-01','2026-10-15',500000,'Active'),
('Uttarakhand Landslide Aid','Landslide','Uttarakhand','2026-10-01','2026-12-31',300000,'Active');

INSERT INTO donation(donor_id,campaign_id,amount,donation_date) VALUES
(1,1,10000,'2026-09-02'),(2,1,25000,'2026-09-05'),(3,1,5000,'2026-09-12'),
(4,1,15000,'2026-09-20'),(5,1,8000,'2026-09-28'),(6,1,30000,'2026-10-03'),
(7,2,12000,'2026-10-05'),(8,2,7000,'2026-10-11'),(9,2,20000,'2026-10-18'),
(10,2,9000,'2026-10-25'),(1,2,15000,'2026-11-02'),(2,2,40000,'2026-11-08'),
(3,2,6000,'2026-11-15'),(4,1,11000,'2026-10-09'),(5,2,18000,'2026-11-20');

INSERT INTO volunteer(name,email,phone,city) VALUES
('Arjun Kumar','arjun@mail.com','9900000001','Delhi'),
('Meera Patel','meera@mail.com','9900000002','Ahmedabad'),
('Sahil Khan','sahil@mail.com','9900000003','Delhi'),
('Divya Rao','divya@mail.com','9900000004','Bengaluru'),
('Manish Yadav','manish@mail.com','9900000005','Patna'),
('Ritu Kapoor','ritu@mail.com','9900000006','Delhi'),
('Aditya Bose','aditya@mail.com','9900000007','Kolkata'),
('Kavya Menon','kavya@mail.com','9900000008','Kochi'),
('Deepak Chauhan','deepak@mail.com','9900000009','Dehradun'),
('Isha Malhotra','isha@mail.com','9900000010','Chandigarh');

INSERT INTO skill(skill_name) VALUES ('First Aid'),('Driving'),('Cooking'),('Counselling'),('Boat Handling');
INSERT INTO volunteer_skill VALUES (1,1),(1,2),(2,1),(3,2),(4,4),(5,5),(6,3),(7,2),(8,4),(9,5),(10,1);

INSERT INTO relief_center(name,city) VALUES
('Guwahati Relief Camp','Guwahati'),('Dehradun Medical Hub','Dehradun'),('Delhi Collection Center','Delhi');

INSERT INTO task(campaign_id,center_id,title,start_dt,end_dt) VALUES
(1,1,'Food packing','2026-09-10 09:00','2026-09-10 13:00'),
(1,1,'Medical camp','2026-09-10 10:00','2026-09-10 16:00'),
(1,1,'Boat rescue support','2026-09-15 08:00','2026-09-15 14:00'),
(2,2,'Tent setup','2026-10-05 09:00','2026-10-05 15:00'),
(2,3,'Blanket collection','2026-10-12 09:00','2026-10-12 12:00'),
(2,2,'Counselling session','2026-11-03 10:00','2026-11-03 14:00');

INSERT INTO assignment(volunteer_id,task_id) VALUES
(1,1),(2,1),(3,2),(4,2),(5,3),(1,3),(6,4),(7,4),(8,5),(9,6),(10,6),(2,5);

INSERT INTO supply_item(item_name,unit) VALUES ('Rice','kg'),('Blanket','pcs'),('Medicine Kit','pcs'),('Water Bottle','pcs');
INSERT INTO inventory VALUES (1,1,500),(1,3,100),(2,2,200),(2,3,80),(3,2,300),(3,4,1000);

INSERT INTO beneficiary(name,family_size,city) VALUES
('Ramesh Family',5,'Guwahati'),('Sita Devi Family',4,'Dehradun'),
('Hari Family',6,'Guwahati'),('Gita Family',3,'Dehradun');

INSERT INTO distribution(center_id,item_id,campaign_id,beneficiary_id,quantity,dist_date) VALUES
(1,1,1,1,50,'2026-09-12'),(1,1,1,3,60,'2026-09-14'),(2,2,2,2,20,'2026-10-20'),(1,3,1,1,5,'2026-09-16');

-- password for every user is  pass123  (sha256 stored)
INSERT INTO users(username,password_hash,role,ref_id) VALUES
('admin',SHA2('pass123',256),'admin',NULL),
('coord1',SHA2('pass123',256),'coordinator',NULL),
('vol1',SHA2('pass123',256),'volunteer',1),
('vol2',SHA2('pass123',256),'volunteer',2),
('donor1',SHA2('pass123',256),'donor',1),
('donor2',SHA2('pass123',256),'donor',2);
