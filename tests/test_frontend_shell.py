from pathlib import Path
import unittest


FRONTEND = Path(__file__).resolve().parents[1] / "static" / "index.html"


class FrontendShellTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = FRONTEND.read_text(encoding="utf-8")

    def test_requested_modalities_are_explicit(self):
        for modality_id, label in (("chat", "Chat"), ("agent", "Agente"), ("generate", "Generar imagen"), ("audio", "Audio"), ("photo", "Foto")):
            self.assertIn(f"['{modality_id}'", self.html)
            self.assertIn(f"'{label}'", self.html)
        self.assertIn("Motor visual no disponible", self.html)
        self.assertIn("Motor de audio no disponible", self.html)

    def test_navigation_keeps_real_chat_and_agent_entrypoints(self):
        for control in ('id="new"', 'id="chats"', 'agentProjects.id=\'agentProjects\'', 'id="agentOpen"', 'id="agentNewProject"'):
            self.assertIn(control, self.html)
        self.assertIn("api('/api/agent/projects')", self.html)
        self.assertIn("api('/api/chats'", self.html)

    def test_settings_shell_keeps_workspace_model_and_safety_controls(self):
        self.assertIn("id='settingsDialog'", self.html)
        for control in ('id="workspace"', 'id="pickWorkspace"', 'id="modelCatalogOpen"', 'id="qaOpen"', 'id="teamOpen"', 'id="appearance"'):
            self.assertIn(control, self.html)
        self.assertIn("cada edición y llamada mcp requiere aprobación", self.html.lower())

    def test_existing_approval_and_attachment_flows_remain_bound(self):
        for marker in ("api('/api/approve-edit'", "api('/api/agent/decide'", "api('/api/terminal/open'", "api('/api/message'", "$('photos').click()", "$('camera').click()"):
            self.assertIn(marker, self.html)


if __name__ == "__main__":
    unittest.main()
