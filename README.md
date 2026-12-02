# Disaster Relief Donation & Volunteer Coordination System

**Submitted by:** Shree Vashist  
**Roll No:** 2501730459  
**Subject:** Database Management Systems (DBMS) Project

DBMS project built with **MySQL 8** and a **Python CLI**. It manages donations, volunteers, relief
centers, supplies and distribution during disaster relief campaigns.

## Project Files
| File | Phase | Description |
|---|---|---|
| `phase1_design.md` | 1 | Entities, ER diagram, normalization (3NF), final schema |
| `phase2_schema.sql` | 2 | Tables, functions, procedures, triggers, sample data |
| `phase3_reports.sql` | 3 | Reports, indexes, EXPLAIN before/after |
| `phase4_security_tests.sql` | 4 | Roles (RBAC), transactions, test cases |
| `cli/app.py` | 5 | Role-based command line application |
| `api/index.py` | 5 | Web dashboard (Flask) deployed on Vercel |
| `schema.sql` | 5 | Phase 2 schema without CREATE/USE DATABASE, used by the web app's one-time `/setup` |
| `vercel.json`, `requirements.txt` | 5 | Vercel deployment settings |
| `screenshots/` | - | Output screenshots of every phase |

## How to Run
1. Install MySQL 8 and Python 3.
2. Open MySQL and run the files in this order:
   ```
   source C:/dbms_project/phase2_schema.sql
   source C:/dbms_project/phase3_reports.sql
   source C:/dbms_project/phase4_security_tests.sql
   ```
3. Install the connector: `pip install mysql-connector-python`
4. Run `python cli/app.py` (it asks for your MySQL password; or set `DB_PASSWORD`).

## Login Details (password for all: `pass123`)
| Username | Role | Access |
|---|---|---|
| admin | Admin | Full access |
| coord1 | Coordinator | Add data, run reports |
| vol1, vol2 | Volunteer | Only own tasks and hours |
| donor1, donor2 | Donor | Only own donations |

## Live Demo (web dashboard)
**Link:** https://YOUR-LINK.vercel.app  (replace with your Vercel link)

Hosted on **Vercel** with the database on **Aiven MySQL**. Use the same logins as above.

---

## Phase 1: Data Modeling & Schema Design
14 tables normalized to 3NF. Full details are in `phase1_design.md`.

**ER Diagram**

![ER Diagram](screenshots/p1_er_diagram.png)

**Final Relational Schema**

![Schema](screenshots/p1_schema.png)

## Phase 2: Procedural Implementation
- Functions: `fn_campaign_total`, `fn_volunteer_hours`
- Procedures: `sp_add_donation`, `sp_distribute` (with COMMIT/ROLLBACK)
- Triggers: reject zero/negative donations, reject overlapping volunteer tasks,
  reject distribution greater than available stock, and reduce stock after distribution
- Sample data: 10 donors, 10 volunteers, 2 campaigns, 15 donations from Sep to Nov 2026

**Tables created**

![Tables](screenshots/p2_tables.png)

**Sample data**

![Donors](screenshots/p2_donors.png)

**Function output**

![Function](screenshots/p2_function.png)

**Trigger: negative donation rejected**

![Negative donation](screenshots/p2_trigger_negative.png)

**Trigger: overlapping task rejected**

![Overlap](screenshots/p2_trigger_overlap.png)

## Phase 3: Queries & Reports
Reports: monthly donation summary, campaign fund utilization, volunteer hours,
supplies distributed per campaign, low stock report.

**Monthly donation report**

![Monthly report](screenshots/p3_monthly.png)

**EXPLAIN before index** (full table scan)

![Before](screenshots/p3_explain_before.png)

**EXPLAIN after index** (index used on `donation_date`)

![After](screenshots/p3_explain_after.png)

## Phase 4: Security, Access Control & Testing
- Roles: admin, coordinator, volunteer, donor
- Views `v_my_tasks` and `v_my_donations` show users only their own records
- Transactions with COMMIT/ROLLBACK inside the procedures
- 13 test cases (valid, invalid, boundary) are listed in `phase4_security_tests.sql`

**Unauthorized access blocked for volunteer**

![Access denied](screenshots/p4_access_denied.png)

## Phase 5: Integration & Interface
The command line app (`cli/app.py`) and the web dashboard (`api/index.py`) both use the same MySQL database from Phases 1 to 4.
The web dashboard shows campaign progress, monthly donations, volunteer hours and low stock, and has forms for donations, assignments, distribution and new donors. Volunteers and donors only see their own records. Database triggers still reject bad data and the page shows the error.

**Admin menu**

![Admin menu](screenshots/p5_admin_menu.png)

**Report from the app**

![Report](screenshots/p5_report.png)

**Invalid donation rejected by the database**

![Error](screenshots/p5_donation_error.png)

**Volunteer sees only own records**

![Volunteer](screenshots/p5_volunteer_view.png)

---

## Real-World Use Cases
- NGOs and government bodies can track funds raised per disaster campaign and how much of the target is reached.
- Coordinators can assign volunteers to tasks without double booking, since overlapping shifts are blocked.
- Relief centers can avoid giving out more supplies than they have, and low stock reports show what is running out.
- To scale it for a larger organization, the database can be moved to a server with replication and backups, and the CLI can be replaced with a web or mobile app using the same schema and procedures.

## Tech Used
MySQL 8, Python 3, mysql-connector-python
