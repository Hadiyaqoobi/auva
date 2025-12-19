-- Analytics views

-- Executive summary
CREATE OR REPLACE VIEW analytics.v_summary AS
WITH fleet AS (
    SELECT 
        COUNT(*) as total,
        COUNT(*) FILTER (WHERE status = 'Active') as active,
        COUNT(*) FILTER (WHERE status IN ('Stored', 'Parked')) as stored,
        AVG(EXTRACT(YEAR FROM CURRENT_DATE) - manufacture_year) as avg_age
    FROM core.dim_aircraft WHERE is_current = TRUE
),
vals AS (
    SELECT 
        SUM(current_market_value) as total_value,
        AVG(current_market_value) as avg_value,
        AVG(confidence_score) as avg_confidence
    FROM core.fact_valuation
    WHERE date_key = (SELECT MAX(date_key) FROM core.fact_valuation)
)
SELECT 
    f.total as fleet_size,
    f.active,
    f.stored,
    ROUND(f.stored::DECIMAL / NULLIF(f.total, 0) * 100, 1) as storage_rate,
    ROUND(f.avg_age, 1) as avg_age,
    v.total_value,
    v.avg_value::BIGINT,
    ROUND(v.avg_confidence * 100, 1) as confidence_pct
FROM fleet f, vals v;

-- Fleet by type
CREATE OR REPLACE VIEW analytics.v_fleet_by_type AS
SELECT 
    t.manufacturer || ' ' || t.model as aircraft_type,
    t.category,
    COUNT(a.aircraft_key) as count,
    COUNT(*) FILTER (WHERE a.status = 'Active') as active,
    ROUND(AVG(EXTRACT(YEAR FROM CURRENT_DATE) - a.manufacture_year), 1) as avg_age,
    SUM(v.current_market_value) as total_value,
    AVG(v.current_market_value)::BIGINT as avg_value
FROM core.dim_aircraft_type t
LEFT JOIN core.dim_aircraft a ON t.aircraft_type_key = a.aircraft_type_key AND a.is_current
LEFT JOIN LATERAL (
    SELECT current_market_value FROM core.fact_valuation fv 
    WHERE fv.aircraft_key = a.aircraft_key ORDER BY date_key DESC LIMIT 1
) v ON TRUE
GROUP BY t.aircraft_type_key, t.manufacturer, t.model, t.category
HAVING COUNT(a.aircraft_key) > 0
ORDER BY count DESC;

-- Market trends
CREATE OR REPLACE VIEW analytics.v_market_trends AS
SELECT 
    DATE_TRUNC('month', d.full_date)::DATE as month,
    t.manufacturer || ' ' || t.model as aircraft_type,
    AVG(v.current_market_value)::BIGINT as avg_value,
    AVG(v.market_lease_rate)::INTEGER as avg_lease,
    COUNT(DISTINCT v.aircraft_key) as sample_size,
    ROUND(((AVG(v.current_market_value) - LAG(AVG(v.current_market_value)) 
        OVER (PARTITION BY t.aircraft_type_key ORDER BY DATE_TRUNC('month', d.full_date))) /
        NULLIF(LAG(AVG(v.current_market_value)) 
        OVER (PARTITION BY t.aircraft_type_key ORDER BY DATE_TRUNC('month', d.full_date)), 0) 
        * 100), 2) as mom_change
FROM core.fact_valuation v
JOIN core.dim_date d ON v.date_key = d.date_key
JOIN core.dim_aircraft a ON v.aircraft_key = a.aircraft_key
JOIN core.dim_aircraft_type t ON a.aircraft_type_key = t.aircraft_type_key
WHERE d.full_date >= CURRENT_DATE - INTERVAL '24 months'
GROUP BY DATE_TRUNC('month', d.full_date), t.aircraft_type_key, t.manufacturer, t.model
ORDER BY aircraft_type, month;

-- Risk dashboard
CREATE OR REPLACE VIEW analytics.v_risk_dashboard AS
SELECT 
    a.registration,
    t.manufacturer || ' ' || t.model as aircraft_type,
    EXTRACT(YEAR FROM CURRENT_DATE) - a.manufacture_year as age,
    a.total_flight_hours as hours,
    o.credit_rating,
    -- Risk scores
    LEAST((EXTRACT(YEAR FROM CURRENT_DATE) - a.manufacture_year) * 4, 100) as age_risk,
    CASE o.credit_rating
        WHEN 'AAA' THEN 5 WHEN 'AA' THEN 10 WHEN 'A' THEN 15
        WHEN 'BBB' THEN 25 WHEN 'BB' THEN 40 WHEN 'B' THEN 55
        ELSE 50
    END as operator_risk,
    CASE 
        WHEN a.next_c_check_due < CURRENT_DATE + INTERVAL '3 months' THEN 80
        WHEN a.next_c_check_due < CURRENT_DATE + INTERVAL '6 months' THEN 50
        ELSE 20
    END as maint_risk
FROM core.dim_aircraft a
JOIN core.dim_aircraft_type t ON a.aircraft_type_key = t.aircraft_type_key
LEFT JOIN core.dim_organization o ON a.current_operator_key = o.organization_key
WHERE a.is_current = TRUE;

-- Lease expirations
CREATE OR REPLACE VIEW analytics.v_lease_expirations AS
SELECT 
    a.registration,
    t.manufacturer || ' ' || t.model as aircraft_type,
    a.lease_end_date,
    (a.lease_end_date - CURRENT_DATE)::INTEGER as days_to_expiry,
    lessor.organization_name as lessor,
    lessee.organization_name as lessee,
    v.current_market_value,
    CASE 
        WHEN a.lease_end_date < CURRENT_DATE THEN 'Expired'
        WHEN a.lease_end_date < CURRENT_DATE + INTERVAL '3 months' THEN '0-3m'
        WHEN a.lease_end_date < CURRENT_DATE + INTERVAL '6 months' THEN '3-6m'
        WHEN a.lease_end_date < CURRENT_DATE + INTERVAL '12 months' THEN '6-12m'
        ELSE '12m+'
    END as bucket
FROM core.dim_aircraft a
JOIN core.dim_aircraft_type t ON a.aircraft_type_key = t.aircraft_type_key
LEFT JOIN core.dim_organization lessor ON a.current_lessor_key = lessor.organization_key
LEFT JOIN core.dim_organization lessee ON a.current_operator_key = lessee.organization_key
LEFT JOIN LATERAL (
    SELECT current_market_value FROM core.fact_valuation fv 
    WHERE fv.aircraft_key = a.aircraft_key ORDER BY date_key DESC LIMIT 1
) v ON TRUE
WHERE a.is_current AND a.lease_type = 'Operating' AND a.lease_end_date IS NOT NULL
ORDER BY a.lease_end_date;
