-- Valuation stored procedures

-- Calculate base value with depreciation
CREATE OR REPLACE FUNCTION core.calc_base_value(
    p_aircraft_type_key INTEGER,
    p_year INTEGER,
    p_date DATE DEFAULT CURRENT_DATE
)
RETURNS TABLE (base_new BIGINT, dep_rate DECIMAL, age DECIMAL, base_dep BIGINT)
LANGUAGE plpgsql AS $$
DECLARE
    v_price BIGINT;
    v_rate DECIMAL;
BEGIN
    SELECT list_price_usd, depreciation_rate_annual
    INTO v_price, v_rate
    FROM core.dim_aircraft_type
    WHERE aircraft_type_key = p_aircraft_type_key;
    
    RETURN QUERY SELECT 
        v_price,
        v_rate,
        EXTRACT(YEAR FROM p_date) - p_year,
        (v_price * POWER(1 - v_rate, EXTRACT(YEAR FROM p_date) - p_year))::BIGINT;
END;
$$;

-- Calculate maintenance adjustment
CREATE OR REPLACE FUNCTION core.calc_maint_adj(
    p_base BIGINT,
    p_hrs_to_check INTEGER
)
RETURNS TABLE (status VARCHAR, adjustment BIGINT)
LANGUAGE plpgsql AS $$
BEGIN
    IF p_hrs_to_check > 4000 THEN
        RETURN QUERY SELECT 'Excellent'::VARCHAR, (p_base * 0.025)::BIGINT;
    ELSIF p_hrs_to_check > 2000 THEN
        RETURN QUERY SELECT 'Good'::VARCHAR, 0::BIGINT;
    ELSIF p_hrs_to_check > 500 THEN
        RETURN QUERY SELECT 'Fair'::VARCHAR, -(p_base * 0.02)::BIGINT;
    ELSE
        RETURN QUERY SELECT 'Check Due'::VARCHAR, -(p_base * 0.05)::BIGINT;
    END IF;
END;
$$;

-- Full valuation
CREATE OR REPLACE FUNCTION core.calc_valuation(p_aircraft_key INTEGER)
RETURNS TABLE (
    registration VARCHAR,
    aircraft_type VARCHAR,
    age DECIMAL,
    base_value BIGINT,
    market_value BIGINT,
    distressed BIGINT,
    lease_rate INTEGER,
    confidence DECIMAL
)
LANGUAGE plpgsql AS $$
DECLARE
    v_ac RECORD;
    v_base RECORD;
    v_maint RECORD;
    v_hours_adj BIGINT;
    v_market BIGINT;
BEGIN
    SELECT a.*, t.model, t.list_price_usd
    INTO v_ac
    FROM core.dim_aircraft a
    JOIN core.dim_aircraft_type t ON a.aircraft_type_key = t.aircraft_type_key
    WHERE a.aircraft_key = p_aircraft_key AND a.is_current = TRUE;
    
    SELECT * INTO v_base FROM core.calc_base_value(
        v_ac.aircraft_type_key, v_ac.manufacture_year
    );
    
    SELECT * INTO v_maint FROM core.calc_maint_adj(
        v_base.base_dep, 
        COALESCE(EXTRACT(EPOCH FROM (v_ac.next_c_check_due - CURRENT_DATE))/3600, 4000)::INTEGER
    );
    
    v_hours_adj := -((v_ac.total_flight_hours - v_base.age * 3500) * 50)::BIGINT;
    v_hours_adj := GREATEST(LEAST(v_hours_adj, v_base.base_dep * 0.1), -v_base.base_dep * 0.1);
    
    v_market := GREATEST(v_base.base_dep + v_hours_adj + v_maint.adjustment, v_ac.list_price_usd * 0.1);
    
    RETURN QUERY SELECT
        v_ac.registration,
        v_ac.model::VARCHAR,
        v_base.age,
        v_base.base_dep,
        v_market,
        (v_market * 0.75)::BIGINT,
        (v_market * 0.0085)::INTEGER,
        0.85::DECIMAL;
END;
$$;

-- Batch valuate portfolio
CREATE OR REPLACE PROCEDURE core.batch_valuate(p_owner_key INTEGER)
LANGUAGE plpgsql AS $$
DECLARE
    v_ac RECORD;
    v_val RECORD;
BEGIN
    FOR v_ac IN 
        SELECT aircraft_key FROM core.dim_aircraft 
        WHERE current_owner_key = p_owner_key AND is_current = TRUE
    LOOP
        SELECT * INTO v_val FROM core.calc_valuation(v_ac.aircraft_key);
        
        INSERT INTO core.fact_valuation (
            aircraft_key, date_key, current_market_value, distressed_value,
            market_lease_rate, confidence_score
        ) VALUES (
            v_ac.aircraft_key, TO_CHAR(CURRENT_DATE, 'YYYYMMDD')::INTEGER,
            v_val.market_value, v_val.distressed, v_val.lease_rate, v_val.confidence
        );
    END LOOP;
END;
$$;
