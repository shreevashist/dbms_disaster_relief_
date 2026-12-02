-- Phase 3: Reports + indexes + EXPLAIN before/after
USE disaster_relief;

-- Report 1: monthly donation summary
SELECT DATE_FORMAT(donation_date,'%Y-%m') AS month, COUNT(*) AS no_of_donations, SUM(amount) AS total
FROM donation GROUP BY month ORDER BY month;

-- Report 2: campaign fund utilization
SELECT c.name, c.target_amount, fn_campaign_total(c.campaign_id) AS raised,
       ROUND(fn_campaign_total(c.campaign_id)/c.target_amount*100,1) AS percent_of_target
FROM campaign c;

-- Report 3: volunteer activity (tasks + hours)
SELECT v.volunteer_id, v.name, COUNT(a.assignment_id) AS tasks_done, fn_volunteer_hours(v.volunteer_id) AS hours
FROM volunteer v LEFT JOIN assignment a ON v.volunteer_id = a.volunteer_id
GROUP BY v.volunteer_id, v.name ORDER BY hours DESC;

-- Report 4: supply distributed per campaign
SELECT c.name AS campaign, s.item_name, SUM(d.quantity) AS total_given
FROM distribution d JOIN campaign c ON d.campaign_id = c.campaign_id
JOIN supply_item s ON d.item_id = s.item_id
GROUP BY c.name, s.item_name;

-- Report 5: low stock (unfulfilled needs) - items below 100
SELECT r.name AS center, s.item_name, i.quantity
FROM inventory i JOIN relief_center r ON i.center_id = r.center_id
JOIN supply_item s ON i.item_id = s.item_id WHERE i.quantity < 100;

-- ---- Index optimization (report 1 & 2 use donation columns) ----
-- BEFORE: type = ALL (full table scan) for the campaign filter
EXPLAIN SELECT SUM(amount) FROM donation WHERE campaign_id = 2 AND donation_date BETWEEN '2026-10-01' AND '2026-10-31';

CREATE INDEX idx_donation_campaign_date ON donation(campaign_id, donation_date);
CREATE INDEX idx_task_start ON task(start_dt, end_dt);
CREATE INDEX idx_distribution_campaign ON distribution(campaign_id);

-- AFTER: type = range, key = idx_donation_campaign_date, fewer rows examined
EXPLAIN SELECT SUM(amount) FROM donation WHERE campaign_id = 2 AND donation_date BETWEEN '2026-10-01' AND '2026-10-31';
-- NOTE: with only 15 rows MySQL may still choose a scan. Insert more rows (or take a screenshot
-- with a bigger dataset) to show the improvement clearly in the report.
