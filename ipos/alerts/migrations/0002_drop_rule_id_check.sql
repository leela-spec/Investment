-- 0002 (R1 F06): rule ids are validated in code against the catalogue (ipos/alerts/rules/catalogue.py RULE_IDS, checked in
-- rules/store.py save_rule_state), not by a 37-id CHECK that every rule wave had to edit in two places.
ALTER TABLE rule_state DROP CONSTRAINT IF EXISTS rule_state_rule_id_check;
