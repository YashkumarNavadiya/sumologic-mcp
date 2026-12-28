import json
import os
from unittest.mock import MagicMock, patch
from sumologic_mcp.server import TOOLS, handle_rpc_request


def test_sumo_mocked():
    assert len(TOOLS) == 4
    os.environ["SUMO_ACCESS_ID"] = "id"
    os.environ["SUMO_ACCESS_KEY"] = "key"
    mock_resp = MagicMock()
    mock_resp.__enter__.return_value = mock_resp
    mock_resp.read.return_value = json.dumps({"collectors": [{"id": 1, "name": "prod-linux"}]}).encode("utf-8")
    with patch("sumologic_mcp.server.urllib.request.urlopen", return_value=mock_resp):
        res = handle_rpc_request({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "sumo_admin", "arguments": {"action": "list_collectors"}}})
        assert json.loads(res["result"]["content"][0]["text"])["collectors"][0]["name"] == "prod-linux"
