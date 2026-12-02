-- Phase 4: RBAC, transactions, test cases (run as root)
USE disaster_relief;

-- ---------- ROLES ----------
CREATE ROLE IF NOT EXISTS 'r_admin','r_coordinator','r_volunteer','r_donor';
GRANT ALL PRIVILEGES ON disaster_relief.* TO 'r_admin';
GRANT SELECT, INSERT, UPDATE ON disaster_relief.* TO 'r_coordinator';
GRANT EXECUTE ON disaster_relief.* TO 'r_coordinator';

-- views so volunteer/donor see ONLY their own rows (username must match users.username)
CREATE OR REPLACE VIEW v_my_donations AS
SELECT d.* FROM donation d JOIN users u ON u.ref_id = d.donor_id
WHERE u.role='donor' AND u.username = SUBSTRING_INDEX(USER(),'@',1);

CREATE OR REPLACE VIEW v_my_tasks AS
SELECT t.title, t.start_dt, t.end_dt FROM assignment a
JOIN task t ON a.task_id = t.task_id JOIN users u ON u.ref_id = a.volunteer_id
WHERE u.role='volunteer' AND u.username = SUBSTRING_INDEX(USER(),'@',1);

GRANT SELECT ON disaster_relief.v_my_tasks TO 'r_volunteer';
GRANT SELECT ON disaster_relief.v_my_donations TO 'r_donor';

CREATE USER IF NOT EXISTS 'admin'@'localhost'  IDENTIFIED BY 'pass123';
CREATE USER IF NOT EXISTS 'coord1'@'localhost' IDENTIFIED BY 'pass123';
CREATE USER IF NOT EXISTS 'vol1'@'localhost'   IDENTIFIED BY 'pass123';
CREATE USER IF NOT EXISTS 'donor1'@'localhost' IDENTIFIED BY 'pass123';
GRANT 'r_admin' TO 'admin'@'localhost';
GRANT 'r_coordinator' TO 'coord1'@'localhost';
GRANT 'r_volunteer' TO 'vol1'@'localhost';
GRANT 'r_donor' TO 'donor1'@'localhost';
SET DEFAULT ROLE ALL TO 'admin'@'localhost','coord1'@'localhost','vol1'@'localhost','donor1'@'localhost';

-- ---------- TEST CASES ----------
-- T1 VALID donation            : CALL sp_add_donation(1,1,5000);            -> inserted, COMMIT
-- T2 INVALID negative donation : CALL sp_add_donation(1,1,-500);            -> ERROR 'Donation amount must be greater than 0', ROLLBACK
-- T3 BOUNDARY zero donation    : CALL sp_add_donation(1,1,0);               -> ERROR (rejected)
-- T4 BOUNDARY amount 0.01      : CALL sp_add_donation(1,1,0.01);            -> accepted
-- T5 INVALID overlap           : INSERT INTO assignment(volunteer_id,task_id) VALUES (3,1);
--                                (vol 3 already on task 2, 10:00-16:00 overlaps task 1) -> ERROR overlapping task
-- T6 INVALID duplicate         : INSERT INTO assignment(volunteer_id,task_id) VALUES (1,1); -> ERROR duplicate / overlap
-- T7 VALID distribution        : CALL sp_distribute(1,1,1,1,10);            -> stock reduced by 10
-- T8 INVALID over-distribution : CALL sp_distribute(1,1,1,1,99999);         -> ERROR 'Not enough stock', ROLLBACK
-- T9 BOUNDARY exact stock      : distribute exactly the remaining qty       -> accepted, stock becomes 0
-- T10 INVALID unknown donor    : CALL sp_add_donation(999,1,100);           -> FK error
-- T11 UNAUTHORIZED             : login as vol1 -> SELECT * FROM donation;   -> ERROR 1142 SELECT command denied
-- T12 UNAUTHORIZED             : login as donor1 -> DELETE FROM donor;      -> ERROR 1142 DELETE command denied
-- T13 OWN RECORDS ONLY         : login as donor1 -> SELECT * FROM v_my_donations; -> only donor 1 rows

-- Run these now to see T1, T2, T5, T8 results:
CALL sp_add_donation(1,1,5000);
SELECT fn_campaign_total(1) AS total_after_T1;
CALL sp_add_donation(1,1,-500);
INSERT INTO assignment(volunteer_id,task_id) VALUES (3,1);
CALL sp_distribute(1,1,1,1,99999);
