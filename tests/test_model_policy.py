import unittest
from model_policy import validate_id, advertised_ids, require_model, catalog, inspect_catalog, MAX_CATALOG_ROWS
from codex_appserver_probe import config_text, Session

class ModelPolicyTests(unittest.TestCase):
    def test_explicit_selection_not_first(self):
        rows=[{"id":"other"},{"id":"llama-local"},{"id":"llama-local"}]
        self.assertEqual(require_model(rows,"llama-local"),"llama-local")
        self.assertEqual(advertised_ids(rows),["other","llama-local"])
    def test_no_silent_fallback(self):
        with self.assertRaises(ValueError):require_model([{"id":"other"}],"missing")
    def test_catalog_distinguishes_advertised_from_validated(self):
        r=catalog([{"id":"gemma-local"}],"gemma-local")
        self.assertTrue(r["available"])
        self.assertFalse(r["live_switch_supported"])
        self.assertFalse(r["capabilities_verified"])
    def test_reject_config_injection(self):
        for value in ("",None,'model"\nweb_search="live"',"/absolute","space here","x"*201):
            with self.assertRaises(ValueError):validate_id(value)
    def test_native_probe_different_model(self):
        s=config_text(8080,8192,"deepseek/local:Q4")
        self.assertIn('model = "deepseek/local:Q4"',s)
        self.assertNotIn('model = "qwen4-local"',s)
        self.assertEqual(Session(None,model="nemotron-local").model,"nemotron-local")
    def test_empty_and_malformed_catalog(self):
        self.assertFalse(catalog([],"local-model")["available"])
        self.assertEqual(advertised_ids([None,{},{"id":123},{"id":"ok"}]),["ok"])
        with self.assertRaises(ValueError):advertised_ids({})
    def test_discovery_advertised_not_verified(self):
        r=inspect_catalog(lambda:{"data":[{"id":"other"},{"id":"qwen4-local"},{"id":"qwen4-local"}]},"qwen4-local")
        self.assertEqual(r["state"],"advertised")
        self.assertEqual(r["advertised"],["other","qwen4-local"])
        self.assertTrue(r["server_responded"])
        self.assertFalse(r["capabilities_verified"])
        self.assertFalse(r["live_switch_supported"])
    def test_discovery_mismatch_and_empty(self):
        for rows,state in (([{"id":"other"}],"configured_model_missing"),([],"empty"),([{"id":"bad alias"}],"invalid_response")):
            r=inspect_catalog(lambda:{"data":rows},"qwen4-local")
            self.assertEqual(r["state"],state)
            self.assertFalse(r["available"])
            self.assertTrue(r["server_responded"])
    def test_discovery_malformed(self):
        for payload in (None,[],{},{"data":"wrong"}):
            self.assertEqual(inspect_catalog(lambda:payload,"local-model")["state"],"invalid_response")
    def test_discovery_limit(self):
        r=inspect_catalog(lambda:{"data":[{"id":"local-model"}]*(MAX_CATALOG_ROWS+1)},"local-model")
        self.assertEqual(r["state"],"catalog_limit")
        self.assertFalse(r["available"])
    def test_discovery_failure_not_secret(self):
        def fail():raise OSError("private error detail")
        r=inspect_catalog(fail,"local-model")
        self.assertEqual(r["state"],"unreachable")
        self.assertFalse(r["server_responded"])
        self.assertNotIn("private error detail",str(r))
if __name__=="__main__":unittest.main()
