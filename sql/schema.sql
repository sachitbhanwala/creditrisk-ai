-- PostgreSQL DDL reference generated from the initial Alembic migration.
-- Apply the actual schema with Alembic so its version table stays synchronized.

CREATE TABLE datasets (
    sha256 VARCHAR(64) NOT NULL,
    source VARCHAR(300) NOT NULL,
    profile JSON NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (sha256)
);

CREATE TABLE model_versions (
    version VARCHAR(110) NOT NULL,
    name VARCHAR(60) NOT NULL,
    dataset_sha256 VARCHAR(64) NOT NULL,
    registry_version VARCHAR(30) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    promoted_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (version)
);

CREATE TABLE customers (
    id VARCHAR(36) NOT NULL,
    dataset_sha256 VARCHAR(64) NOT NULL,
    split VARCHAR(12) NOT NULL,
    PRIMARY KEY (id),
    FOREIGN KEY(dataset_sha256) REFERENCES datasets (sha256)
);

CREATE INDEX ix_customers_dataset_sha256 ON customers (dataset_sha256);

CREATE TABLE predictions (
    id VARCHAR(36) NOT NULL,
    request_id VARCHAR(36) NOT NULL,
    model_version VARCHAR(110) NOT NULL,
    probability FLOAT NOT NULL,
    risk VARCHAR(20) NOT NULL,
    recommendation VARCHAR(100) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    latency_ms FLOAT NOT NULL,
    source VARCHAR(12) NOT NULL,
    missing_fields JSON NOT NULL,
    engineered JSON NOT NULL,
    explanation JSON NOT NULL,
    PRIMARY KEY (id),
    CHECK (risk in ('low', 'moderate', 'high', 'very_high')),
    CHECK (probability between 0 and 1),
    FOREIGN KEY(model_version) REFERENCES model_versions (version)
);

CREATE INDEX ix_predictions_created_at ON predictions (created_at);

CREATE INDEX ix_predictions_model_recent ON predictions (model_version, created_at);

CREATE INDEX ix_predictions_request_id ON predictions (request_id);

CREATE INDEX ix_predictions_risk ON predictions (risk);

CREATE TABLE audit_logs (
    id SERIAL NOT NULL,
    prediction_id VARCHAR(36),
    request_id VARCHAR(36) NOT NULL,
    event VARCHAR(40) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    details JSON NOT NULL,
    PRIMARY KEY (id),
    FOREIGN KEY(prediction_id) REFERENCES predictions (id)
);

CREATE INDEX ix_audit_logs_created_at ON audit_logs (created_at);

CREATE INDEX ix_audit_logs_event ON audit_logs (event);

CREATE INDEX ix_audit_logs_prediction_id ON audit_logs (prediction_id);

CREATE INDEX ix_audit_logs_request_id ON audit_logs (request_id);

CREATE TABLE credit_history (
    customer_id VARCHAR(36) NOT NULL,
    credit_limit INTEGER NOT NULL,
    defaulted SMALLINT NOT NULL,
    PRIMARY KEY (customer_id),
    CHECK (credit_limit > 0),
    CHECK (defaulted in (0, 1)),
    FOREIGN KEY(customer_id) REFERENCES customers (id)
);

CREATE TABLE engineered_features (
    customer_id VARCHAR(36) NOT NULL,
    features JSON NOT NULL,
    PRIMARY KEY (customer_id),
    FOREIGN KEY(customer_id) REFERENCES customers (id)
);

CREATE TABLE monthly_repayments (
    customer_id VARCHAR(36) NOT NULL,
    month_offset SMALLINT NOT NULL,
    bill_amount INTEGER NOT NULL,
    payment_amount INTEGER NOT NULL,
    repayment_status SMALLINT NOT NULL,
    PRIMARY KEY (customer_id, month_offset),
    CHECK (month_offset between 1 and 6),
    CHECK (payment_amount >= 0),
    CHECK (repayment_status between -2 and 8),
    FOREIGN KEY(customer_id) REFERENCES customers (id)
);
