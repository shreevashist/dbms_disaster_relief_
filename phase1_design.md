# Phase 1 - Data Modeling & Schema Design
Project: Disaster Relief Donation & Volunteer Coordination System (MySQL)

## 1. Entities
Donor, Campaign, Donation, Volunteer, Skill, Volunteer_Skill, Relief_Center, Task,
Assignment, Supply_Item, Inventory, Beneficiary, Distribution, Users

## 2. ER Diagram (Mermaid - paste at mermaid.live to get the image)
```mermaid
erDiagram
    DONOR ||--o{ DONATION : makes
    CAMPAIGN ||--o{ DONATION : receives
    CAMPAIGN ||--o{ TASK : has
    RELIEF_CENTER ||--o{ TASK : hosts
    VOLUNTEER ||--o{ ASSIGNMENT : does
    TASK ||--o{ ASSIGNMENT : gets
    VOLUNTEER ||--o{ VOLUNTEER_SKILL : has
    SKILL ||--o{ VOLUNTEER_SKILL : "known by"
    RELIEF_CENTER ||--o{ INVENTORY : stores
    SUPPLY_ITEM ||--o{ INVENTORY : "stored as"
    RELIEF_CENTER ||--o{ DISTRIBUTION : gives
    SUPPLY_ITEM ||--o{ DISTRIBUTION : item
    CAMPAIGN ||--o{ DISTRIBUTION : for
    BENEFICIARY ||--o{ DISTRIBUTION : receives
```
Cardinalities: Donor 1:N Donation, Campaign 1:N Donation, Campaign 1:N Task,
Volunteer M:N Task (via Assignment), Volunteer M:N Skill (via Volunteer_Skill),
Relief_Center M:N Supply_Item (via Inventory), Distribution links Center, Item, Campaign, Beneficiary.

## 3. Normalization
- **1NF:** all columns atomic. First draft had a "skills" column like "first aid, driving" in Volunteer,
  so it was moved to Skill + Volunteer_Skill.
- **2NF:** Inventory has composite key (center_id, item_id); quantity depends on both. Item name is NOT
  stored there, it is in Supply_Item (it depended only on item_id).
- **3NF:** No transitive dependency. Donor city, campaign details, center details are stored once in their
  own tables and referenced by FK only. Donation stores donor_id and campaign_id, not their names.
  Assignment has no hours column because hours can be calculated from Task start/end (avoids redundancy).
- All tables are in 3NF (and BCNF since every determinant is a candidate key).

## 4. Final Relational Schema (PK underlined by *, FK marked)
- donor(*donor_id, name, email UNIQUE, phone, city)
- campaign(*campaign_id, name, disaster_type, location, start_date, end_date, target_amount, status)
- donation(*donation_id, donor_id FK, campaign_id FK, amount, donation_date)
- volunteer(*volunteer_id, name, email UNIQUE, phone, city)
- skill(*skill_id, skill_name UNIQUE)
- volunteer_skill(*volunteer_id FK, *skill_id FK)
- relief_center(*center_id, name, city)
- task(*task_id, campaign_id FK, center_id FK, title, start_dt, end_dt)
- assignment(*assignment_id, volunteer_id FK, task_id FK, UNIQUE(volunteer_id, task_id))
- supply_item(*item_id, item_name UNIQUE, unit)
- inventory(*center_id FK, *item_id FK, quantity)
- beneficiary(*beneficiary_id, name, family_size, city)
- distribution(*dist_id, center_id FK, item_id FK, campaign_id FK, beneficiary_id FK, quantity, dist_date)
- users(*user_id, username UNIQUE, password_hash, role, ref_id)  -- role: admin/coordinator/volunteer/donor,
  ref_id = donor_id or volunteer_id

This schema is used unchanged in Phases 2 to 5.
