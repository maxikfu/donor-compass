FEATURES_VIEW = """
CREATE OR REPLACE VIEW donor_features AS
WITH
as_of AS (
    SELECT coalesce(max(gift_date), current_date) AS day FROM gifts
),
latest_gift AS (
    SELECT constituent_id, max(gift_date) AS day FROM gifts GROUP BY constituent_id
),
last_holiday AS (
    SELECT DISTINCT gifts.constituent_id
    FROM gifts, as_of
    WHERE gifts.gift_date BETWEEN make_date(year(as_of.day) - 1, 11, 1)
        AND make_date(year(as_of.day) - 1, 12, 31)
),
promises AS (
    SELECT constituent_id, max(date) AS day
    FROM contacts
    WHERE outcome = 'Will give at year end'
    GROUP BY constituent_id
),
tours AS (
    SELECT
        constituent_id,
        max(date) FILTER (WHERE outcome = 'Asked for a tour') AS asked,
        max(date) FILTER (WHERE contact_type = 'Warehouse tour') AS toured
    FROM contacts
    GROUP BY constituent_id
),
touches AS (
    SELECT constituent_id, max(date) AS day FROM contacts GROUP BY constituent_id
)
SELECT
    donor.constituent_id,
    as_of.day AS as_of,
    donor.constituent_type,
    donor.zip,
    coalesce(donor.assigned_to, 'unassigned') AS assigned_to,
    coalesce(donor.has_email, false) AS has_email,
    coalesce(donor.has_phone, false) AS has_phone,
    coalesce(donor.do_not_solicit, false) AS do_not_solicit,
    donor.first_gift_date,
    donor.last_gift_date,
    donor.last_gift_amount,
    coalesce(donor.gift_count, 0) AS gift_count,
    coalesce(donor.lifetime_giving_since_2024, 0) AS lifetime_giving,
    donor.largest_gift,
    coalesce(donor.gave_fy25, false) AS gave_fy25,
    coalesce(donor.gave_fy26, false) AS gave_fy26,
    coalesce(donor.gave_fy27_so_far, false) AS gave_fy27,
    coalesce(donor.gave_fy26, false) AND NOT coalesce(donor.gave_fy27_so_far, false)
        AS lapsed,
    coalesce(donor.monthly_status, 'none') AS monthly_status,
    coalesce(donor.monthly_status = 'Card failed', false) AS card_failed,
    donor.monthly_amount,
    coalesce(donor.giving_society_fy26, 'none') AS giving_society,
    coalesce(donor.volunteer_hours_last_12_mo, 0) AS volunteer_hours,
    CASE
        WHEN donor.events_attended IS NULL THEN 0
        ELSE len(string_split(donor.events_attended, ';'))
    END AS events_count,
    coalesce(donor.first_gift_date >= as_of.day - INTERVAL 60 DAY, false)
        AS new_this_season,
    last_holiday.constituent_id IS NOT NULL AS gave_last_holiday,
    promises.day IS NOT NULL
        AND (latest_gift.day IS NULL OR latest_gift.day <= promises.day)
        AS promise_open,
    date_diff('day', promises.day, as_of.day) AS promise_age_days,
    tours.asked IS NOT NULL AND (tours.toured IS NULL OR tours.toured < tours.asked)
        AS tour_requested_unmet,
    date_diff('day', touches.day, as_of.day) AS days_since_contact,
    date_diff('day', donor.last_gift_date, as_of.day) AS days_since_gift,
    zip_context.town AS zip_town,
    zip_context.in_service_area AS zip_in_service_area,
    zip_context.food_insecurity_pct AS zip_food_insecurity_pct,
    zip_context.capacity_index AS zip_capacity_index,
    zip_context.need_index AS zip_need_index,
    zip_context.local_need_line
FROM constituents AS donor
CROSS JOIN as_of
LEFT JOIN latest_gift ON latest_gift.constituent_id = donor.constituent_id
LEFT JOIN last_holiday ON last_holiday.constituent_id = donor.constituent_id
LEFT JOIN promises ON promises.constituent_id = donor.constituent_id
LEFT JOIN tours ON tours.constituent_id = donor.constituent_id
LEFT JOIN touches ON touches.constituent_id = donor.constituent_id
LEFT JOIN zip_context ON zip_context.zip = donor.zip
"""
