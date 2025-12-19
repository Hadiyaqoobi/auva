-- AeroValue Database Schema
-- Star schema for aircraft valuation analytics

-- Schemas
CREATE SCHEMA IF NOT EXISTS core;
CREATE SCHEMA IF NOT EXISTS staging;
CREATE SCHEMA IF NOT EXISTS analytics;
CREATE SCHEMA IF NOT EXISTS ml;

-- Date dimension (pre-populated 2000-2035)
CREATE TABLE core.dim_date (
    date_key INTEGER PRIMARY KEY,
    full_date DATE NOT NULL UNIQUE,
    year SMALLINT NOT NULL,
    quarter SMALLINT NOT NULL,
    month SMALLINT NOT NULL,
    week SMALLINT NOT NULL,
    day_of_month SMALLINT NOT NULL,
    day_of_week SMALLINT NOT NULL,
    day_name VARCHAR(10) NOT NULL,
    month_name VARCHAR(10) NOT NULL,
    quarter_name VARCHAR(2) NOT NULL,
    is_weekend BOOLEAN NOT NULL,
    is_holiday BOOLEAN DEFAULT FALSE,
    fiscal_year SMALLINT,
    fiscal_quarter SMALLINT
);

-- Aircraft type master data
CREATE TABLE core.dim_aircraft_type (
    aircraft_type_key SERIAL PRIMARY KEY,
    icao_code VARCHAR(4) NOT NULL,
    iata_code VARCHAR(3),
    manufacturer VARCHAR(50) NOT NULL,
    model VARCHAR(50) NOT NULL,
    series VARCHAR(20),
    variant VARCHAR(30),
    category VARCHAR(30) NOT NULL, -- Narrowbody, Widebody, Regional, Cargo
    family VARCHAR(30),
    
    -- Specs
    mtow_kg INTEGER,
    range_nm INTEGER,
    typical_seats INTEGER,
    cargo_capacity_kg INTEGER,
    engine_count SMALLINT DEFAULT 2,
    engine_type VARCHAR(50),
    
    -- Valuation params
    list_price_usd BIGINT,
    depreciation_rate_annual DECIMAL(5,4) DEFAULT 0.04,
    typical_service_life_years SMALLINT DEFAULT 25,
    
    -- Status
    is_in_production BOOLEAN DEFAULT TRUE,
    first_flight_date DATE,
    
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(manufacturer, model, series)
);

-- Individual aircraft (SCD Type 2)
CREATE TABLE core.dim_aircraft (
    aircraft_key SERIAL PRIMARY KEY,
    aircraft_type_key INTEGER REFERENCES core.dim_aircraft_type(aircraft_type_key),
    
    -- Identifiers
    registration VARCHAR(20) NOT NULL,
    msn VARCHAR(20),
    line_number INTEGER,
    
    -- Build info
    manufacturer VARCHAR(50),
    manufacture_year SMALLINT,
    manufacture_date DATE,
    delivery_date DATE,
    
    -- Configuration
    seat_config VARCHAR(20),
    cabin_config VARCHAR(50),
    mtow_kg INTEGER,
    
    -- Engines
    engine_type VARCHAR(50),
    engine_msn_1 VARCHAR(20),
    engine_msn_2 VARCHAR(20),
    
    -- Status
    status VARCHAR(20) DEFAULT 'Active', -- Active, Stored, Parked, Scrapped, Written Off
    
    -- Ownership
    current_owner_key INTEGER,
    current_operator_key INTEGER,
    current_lessor_key INTEGER,
    lease_type VARCHAR(20), -- Operating, Finance, Owned
    lease_start_date DATE,
    lease_end_date DATE,
    
    -- Utilization
    total_flight_hours INTEGER DEFAULT 0,
    total_flight_cycles INTEGER DEFAULT 0,
    hours_since_new INTEGER,
    cycles_since_new INTEGER,
    
    -- Maintenance
    last_c_check_date DATE,
    next_c_check_due DATE,
    last_d_check_date DATE,
    
    -- SCD Type 2 fields
    effective_date DATE DEFAULT CURRENT_DATE,
    expiration_date DATE DEFAULT '9999-12-31',
    is_current BOOLEAN DEFAULT TRUE,
    
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_aircraft_reg ON core.dim_aircraft(registration);
CREATE INDEX idx_aircraft_type ON core.dim_aircraft(aircraft_type_key);
CREATE INDEX idx_aircraft_current ON core.dim_aircraft(is_current) WHERE is_current = TRUE;

-- Organizations (airlines, lessors, owners, MROs)
CREATE TABLE core.dim_organization (
    organization_key SERIAL PRIMARY KEY,
    organization_name VARCHAR(100) NOT NULL,
    organization_type VARCHAR(30) NOT NULL, -- Airline, Lessor, Bank, MRO, OEM
    
    iata_code VARCHAR(3),
    icao_code VARCHAR(4),
    
    headquarters_country VARCHAR(50),
    headquarters_city VARCHAR(50),
    region VARCHAR(30),
    
    -- Airline specific
    alliance VARCHAR(30),
    fleet_size INTEGER,
    
    -- Financial
    credit_rating VARCHAR(10),
    annual_revenue_usd BIGINT,
    
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Geography dimension
CREATE TABLE core.dim_geography (
    geography_key SERIAL PRIMARY KEY,
    country_code VARCHAR(3) NOT NULL,
    country_name VARCHAR(100) NOT NULL,
    region VARCHAR(50),
    subregion VARCHAR(50),
    
    airport_code VARCHAR(4),
    airport_name VARCHAR(100),
    city VARCHAR(100),
    
    latitude DECIMAL(9,6),
    longitude DECIMAL(9,6),
    timezone VARCHAR(50),
    
    gdp_per_capita_usd INTEGER,
    aviation_market_tier SMALLINT -- 1=developed, 2=emerging, 3=frontier
);

-- Engine dimension
CREATE TABLE core.dim_engine (
    engine_key SERIAL PRIMARY KEY,
    engine_type VARCHAR(50) NOT NULL,
    manufacturer VARCHAR(50) NOT NULL,
    
    thrust_lbs INTEGER,
    bypass_ratio DECIMAL(4,2),
    
    shop_visit_interval_fh INTEGER,
    shop_visit_cost_usd INTEGER,
    
    compatible_aircraft TEXT[], -- array of aircraft types
    
    is_in_production BOOLEAN DEFAULT TRUE
);

-- Valuation fact table
CREATE TABLE core.fact_valuation (
    valuation_key BIGSERIAL PRIMARY KEY,
    
    -- Dimensions
    aircraft_key INTEGER NOT NULL REFERENCES core.dim_aircraft(aircraft_key),
    date_key INTEGER NOT NULL REFERENCES core.dim_date(date_key),
    aircraft_type_key INTEGER REFERENCES core.dim_aircraft_type(aircraft_type_key),
    appraiser_org_key INTEGER REFERENCES core.dim_organization(organization_key),
    
    -- Values (USD)
    base_value BIGINT,
    current_market_value BIGINT NOT NULL,
    distressed_value BIGINT,
    part_out_value BIGINT,
    future_value_12m BIGINT,
    future_value_24m BIGINT,
    
    -- Lease rates (monthly USD)
    market_lease_rate INTEGER,
    
    -- Adjustments
    maintenance_adjustment BIGINT DEFAULT 0,
    hours_adjustment BIGINT DEFAULT 0,
    market_adjustment BIGINT DEFAULT 0,
    
    -- Aircraft state at valuation
    age_years DECIMAL(4,1),
    hours_since_new INTEGER,
    cycles_since_new INTEGER,
    hours_to_next_check INTEGER,
    
    -- Model info
    valuation_type VARCHAR(30), -- Desktop, Physical, Full
    model_version VARCHAR(20),
    confidence_score DECIMAL(3,2),
    confidence_interval_low BIGINT,
    confidence_interval_high BIGINT,
    
    -- AI reasoning
    reasoning TEXT,
    
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_valuation_aircraft ON core.fact_valuation(aircraft_key, date_key DESC);
CREATE INDEX idx_valuation_date ON core.fact_valuation(date_key);

-- Transaction fact table
CREATE TABLE core.fact_transaction (
    transaction_key BIGSERIAL PRIMARY KEY,
    transaction_id VARCHAR(50) UNIQUE,
    
    -- Dimensions
    aircraft_key INTEGER NOT NULL REFERENCES core.dim_aircraft(aircraft_key),
    date_key INTEGER NOT NULL REFERENCES core.dim_date(date_key),
    seller_org_key INTEGER REFERENCES core.dim_organization(organization_key),
    buyer_org_key INTEGER REFERENCES core.dim_organization(organization_key),
    
    transaction_date DATE NOT NULL,
    transaction_type VARCHAR(30) NOT NULL, -- Sale, Lease_Start, Lease_End, Repo
    
    -- Financials
    transaction_value BIGINT,
    appraised_value BIGINT,
    transaction_premium BIGINT, -- diff from appraised
    
    lease_rate_monthly INTEGER,
    lease_term_months INTEGER,
    security_deposit BIGINT,
    maintenance_reserves_monthly INTEGER,
    
    -- Aircraft condition at transaction
    hours_at_transaction INTEGER,
    cycles_at_transaction INTEGER,
    maintenance_status VARCHAR(30),
    
    -- Context
    market_conditions VARCHAR(20), -- Strong, Normal, Weak, Distressed
    
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Daily utilization fact
CREATE TABLE core.fact_utilization (
    utilization_key BIGSERIAL PRIMARY KEY,
    aircraft_key INTEGER NOT NULL REFERENCES core.dim_aircraft(aircraft_key),
    date_key INTEGER NOT NULL REFERENCES core.dim_date(date_key),
    
    flight_hours DECIMAL(5,2) DEFAULT 0,
    flight_cycles INTEGER DEFAULT 0,
    
    status VARCHAR(20), -- Revenue, Training, Ferry, Maintenance, AOG
    
    origin_key INTEGER REFERENCES core.dim_geography(geography_key),
    destination_key INTEGER REFERENCES core.dim_geography(geography_key),
    
    UNIQUE(aircraft_key, date_key)
);

-- Market indicators fact
CREATE TABLE core.fact_market_indicator (
    indicator_key BIGSERIAL PRIMARY KEY,
    date_key INTEGER NOT NULL REFERENCES core.dim_date(date_key),
    
    -- Fuel
    jet_fuel_usd_gallon DECIMAL(6,3),
    brent_crude_usd_barrel DECIMAL(7,2),
    
    -- Interest rates
    fed_funds_rate DECIMAL(5,2),
    libor_3m DECIMAL(5,2),
    
    -- Economic
    us_gdp_growth DECIMAL(5,2),
    global_gdp_growth DECIMAL(5,2),
    us_cpi_yoy DECIMAL(5,2),
    
    -- Aviation specific
    global_rpk_growth DECIMAL(5,2),
    global_capacity_growth DECIMAL(5,2),
    aircraft_storage_rate DECIMAL(5,2),
    
    UNIQUE(date_key)
);

-- ML Feature Store
CREATE TABLE ml.feature_store (
    feature_key BIGSERIAL PRIMARY KEY,
    aircraft_key INTEGER NOT NULL,
    feature_date DATE NOT NULL,
    
    -- Aircraft features
    age_years DECIMAL(5,2),
    age_months INTEGER,
    hours_total INTEGER,
    cycles_total INTEGER,
    hours_per_cycle DECIMAL(5,2),
    annual_utilization INTEGER,
    utilization_ratio DECIMAL(4,2),
    
    -- Maintenance features
    hours_since_last_c DECIMAL(8,1),
    hours_to_next_c DECIMAL(8,1),
    months_since_last_c INTEGER,
    maintenance_status_score DECIMAL(3,2),
    
    -- Market features
    type_storage_rate DECIMAL(5,2),
    type_transaction_volume INTEGER,
    type_avg_value BIGINT,
    type_value_trend_3m DECIMAL(5,2),
    type_value_trend_12m DECIMAL(5,2),
    
    -- Economic features
    fuel_price DECIMAL(6,3),
    interest_rate DECIMAL(5,2),
    gdp_growth DECIMAL(5,2),
    
    -- Derived
    value_per_hour DECIMAL(10,2),
    depreciation_rate_actual DECIMAL(5,4),
    
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(aircraft_key, feature_date)
);

-- Model registry
CREATE TABLE ml.model_registry (
    model_key SERIAL PRIMARY KEY,
    model_name VARCHAR(100) NOT NULL,
    model_type VARCHAR(50) NOT NULL,
    model_version VARCHAR(20) NOT NULL,
    
    -- Training info
    training_date TIMESTAMP,
    training_samples INTEGER,
    feature_count INTEGER,
    
    -- Performance metrics
    r2_score DECIMAL(5,4),
    rmse DECIMAL(15,2),
    mae DECIMAL(15,2),
    mape DECIMAL(5,2),
    
    -- Model artifacts
    model_path VARCHAR(255),
    feature_importance JSONB,
    hyperparameters JSONB,
    
    is_production BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    UNIQUE(model_name, model_version)
);

-- Prediction log for monitoring
CREATE TABLE ml.prediction_log (
    prediction_key BIGSERIAL PRIMARY KEY,
    model_key INTEGER REFERENCES ml.model_registry(model_key),
    aircraft_key INTEGER,
    
    request_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    -- Prediction
    predicted_value BIGINT,
    confidence_score DECIMAL(3,2),
    prediction_interval_low BIGINT,
    prediction_interval_high BIGINT,
    
    -- Features used (for debugging)
    features_used JSONB,
    
    -- Actual (filled in later for monitoring)
    actual_value BIGINT,
    
    inference_time_ms INTEGER
);

-- Seed aircraft types
INSERT INTO core.dim_aircraft_type (icao_code, iata_code, manufacturer, model, series, category, family, typical_seats, range_nm, list_price_usd, depreciation_rate_annual) VALUES
('B738', '738', 'Boeing', '737', '800', 'Narrowbody', '737NG', 162, 2935, 48000000, 0.040),
('B38M', '7M8', 'Boeing', '737', 'MAX 8', 'Narrowbody', '737MAX', 162, 3550, 58000000, 0.035),
('B739', '739', 'Boeing', '737', '900ER', 'Narrowbody', '737NG', 178, 2950, 52000000, 0.038),
('A319', '319', 'Airbus', 'A319', '100', 'Narrowbody', 'A320', 124, 3750, 35000000, 0.042),
('A320', '320', 'Airbus', 'A320', '200', 'Narrowbody', 'A320', 150, 3300, 42000000, 0.042),
('A20N', '32N', 'Airbus', 'A320', 'neo', 'Narrowbody', 'A320neo', 150, 3500, 55000000, 0.032),
('A321', '321', 'Airbus', 'A321', '200', 'Narrowbody', 'A320', 185, 3200, 50000000, 0.040),
('A21N', '32Q', 'Airbus', 'A321', 'neo', 'Narrowbody', 'A320neo', 185, 4000, 65000000, 0.030),
('B77W', '77W', 'Boeing', '777', '300ER', 'Widebody', '777', 365, 7370, 160000000, 0.045),
('B772', '772', 'Boeing', '777', '200ER', 'Widebody', '777', 301, 5240, 95000000, 0.048),
('B788', '788', 'Boeing', '787', '8', 'Widebody', '787', 242, 7355, 125000000, 0.038),
('B789', '789', 'Boeing', '787', '9', 'Widebody', '787', 290, 7635, 145000000, 0.038),
('A333', '333', 'Airbus', 'A330', '300', 'Widebody', 'A330', 277, 6350, 85000000, 0.048),
('A339', '339', 'Airbus', 'A330', '900neo', 'Widebody', 'A330neo', 287, 7200, 120000000, 0.036),
('A359', '359', 'Airbus', 'A350', '900', 'Widebody', 'A350', 315, 8100, 155000000, 0.036),
('A35K', '351', 'Airbus', 'A350', '1000', 'Widebody', 'A350', 366, 8700, 175000000, 0.035),
('E190', 'E90', 'Embraer', 'E190', 'E2', 'Regional', 'E-Jet E2', 97, 2850, 35000000, 0.050),
('E195', 'E95', 'Embraer', 'E195', 'E2', 'Regional', 'E-Jet E2', 120, 2600, 42000000, 0.050);

-- Populate date dimension
INSERT INTO core.dim_date
SELECT 
    TO_CHAR(d, 'YYYYMMDD')::INTEGER as date_key,
    d as full_date,
    EXTRACT(YEAR FROM d)::SMALLINT as year,
    EXTRACT(QUARTER FROM d)::SMALLINT as quarter,
    EXTRACT(MONTH FROM d)::SMALLINT as month,
    EXTRACT(WEEK FROM d)::SMALLINT as week,
    EXTRACT(DAY FROM d)::SMALLINT as day_of_month,
    EXTRACT(ISODOW FROM d)::SMALLINT as day_of_week,
    TO_CHAR(d, 'Day') as day_name,
    TO_CHAR(d, 'Month') as month_name,
    'Q' || EXTRACT(QUARTER FROM d) as quarter_name,
    EXTRACT(ISODOW FROM d) IN (6, 7) as is_weekend,
    FALSE as is_holiday,
    EXTRACT(YEAR FROM d)::SMALLINT as fiscal_year,
    EXTRACT(QUARTER FROM d)::SMALLINT as fiscal_quarter
FROM generate_series('2000-01-01'::date, '2035-12-31'::date, '1 day'::interval) d;
