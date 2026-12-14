CREATE TABLE governance_audit_log (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                provider        TEXT    NOT NULL,
                external_id     TEXT    NOT NULL,
                action          TEXT    NOT NULL CHECK(action IN (
                                    'CREATE_CLASSIFICATION',
                                    'UPDATE_CLASSIFICATION',
                                    'ROLLBACK'
                                )),
                before_json     TEXT,
                after_json      TEXT,
                changed_at      DATETIME NOT NULL DEFAULT (datetime('now')),
                changed_by      TEXT,
                reason          TEXT
            )