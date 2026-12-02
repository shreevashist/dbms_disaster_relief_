# Phase 5: CLI for Disaster Relief System (uses the Phase 1-4 MySQL database)
# install:  pip install mysql-connector-python
import hashlib
import getpass
import mysql.connector

import os
DB = dict(host=os.environ.get("DB_HOST", "localhost"),
          port=int(os.environ.get("DB_PORT", 3306)),
          user=os.environ.get("DB_USER", "root"),
          password=os.environ.get("DB_PASSWORD") or getpass.getpass("MySQL password: "),
          database=os.environ.get("DB_NAME", "disaster_relief"))

conn = mysql.connector.connect(**DB)
cur = conn.cursor()


def show(query, params=()):
    """run a select and print rows in simple table form"""
    cur.execute(query, params)
    cols = [c[0] for c in cur.description]
    print("\n" + " | ".join(cols))
    print("-" * 60)
    for row in cur.fetchall():
        print(" | ".join(str(x) for x in row))


def login():
    username = input("Username: ")
    pwd = getpass.getpass("Password: ")
    h = hashlib.sha256(pwd.encode()).hexdigest()
    cur.execute("SELECT role, ref_id FROM users WHERE username=%s AND password_hash=%s",
                (username, h))
    return cur.fetchone()      # None if wrong login


def staff_menu(role):
    while True:
        print(f"\n--- {role.upper()} MENU ---")
        print("1. Add donor\n2. Record donation\n3. Add volunteer\n4. Assign volunteer to task")
        print("5. Distribute supplies\n6. Monthly donation report\n7. Campaign fund report")
        print("8. Volunteer hours report\n9. Low stock report\n0. Logout")
        ch = input("Choice: ")
        try:
            if ch == "1":
                cur.execute("INSERT INTO donor(name,email,phone,city) VALUES (%s,%s,%s,%s)",
                            (input("Name: "), input("Email: "), input("Phone: "), input("City: ")))
                conn.commit(); print("Donor added.")
            elif ch == "2":
                cur.callproc("sp_add_donation", (int(input("Donor id: ")),
                             int(input("Campaign id: ")), float(input("Amount: "))))
                conn.commit(); print("Donation recorded.")
            elif ch == "3":
                cur.execute("INSERT INTO volunteer(name,email,phone,city) VALUES (%s,%s,%s,%s)",
                            (input("Name: "), input("Email: "), input("Phone: "), input("City: ")))
                conn.commit(); print("Volunteer added.")
            elif ch == "4":
                cur.execute("INSERT INTO assignment(volunteer_id,task_id) VALUES (%s,%s)",
                            (int(input("Volunteer id: ")), int(input("Task id: "))))
                conn.commit(); print("Assigned.")
            elif ch == "5":
                cur.callproc("sp_distribute", (int(input("Center id: ")), int(input("Item id: ")),
                             int(input("Campaign id: ")), int(input("Beneficiary id: ")),
                             int(input("Quantity: "))))
                conn.commit(); print("Distribution done, stock updated.")
            elif ch == "6":
                show("SELECT DATE_FORMAT(donation_date,'%Y-%m') AS month, COUNT(*) AS donations, "
                     "SUM(amount) AS total FROM donation GROUP BY month ORDER BY month")
            elif ch == "7":
                show("SELECT name, target_amount, fn_campaign_total(campaign_id) AS raised FROM campaign")
            elif ch == "8":
                show("SELECT volunteer_id, name, fn_volunteer_hours(volunteer_id) AS hours FROM volunteer")
            elif ch == "9":
                show("SELECT r.name, s.item_name, i.quantity FROM inventory i "
                     "JOIN relief_center r ON i.center_id=r.center_id "
                     "JOIN supply_item s ON i.item_id=s.item_id WHERE i.quantity<100")
            elif ch == "0":
                break
            else:
                print("Invalid choice.")
        except mysql.connector.Error as e:
            conn.rollback()
            print("Database error:", e.msg)
        except ValueError:
            print("Please enter numbers where needed.")


def volunteer_menu(vid):
    # volunteer can only see own records (query always filtered by own id)
    print("\n--- VOLUNTEER MENU ---")
    show("SELECT t.title, t.start_dt, t.end_dt FROM assignment a JOIN task t "
         "ON a.task_id=t.task_id WHERE a.volunteer_id=%s", (vid,))
    cur.execute("SELECT fn_volunteer_hours(%s)", (vid,))
    print("\nTotal volunteer hours:", cur.fetchone()[0])


def donor_menu(did):
    print("\n--- DONOR MENU ---")
    show("SELECT d.donation_id, c.name AS campaign, d.amount, d.donation_date FROM donation d "
         "JOIN campaign c ON d.campaign_id=c.campaign_id WHERE d.donor_id=%s", (did,))


def main():
    print("=== Disaster Relief Donation & Volunteer Coordination System ===")
    user = login()
    if user is None:
        print("Wrong username or password.")
        return
    role, ref_id = user
    print("Logged in as", role)
    if role in ("admin", "coordinator"):
        staff_menu(role)
    elif role == "volunteer":
        volunteer_menu(ref_id)
    else:
        donor_menu(ref_id)
    conn.close()


main()
