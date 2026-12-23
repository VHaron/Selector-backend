import unittest
import tempfile
import json
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from main import app
from selector_backend import state, profile


class TerminalTest(unittest.TestCase):
    def test_storage(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(profile,"SETTINGS_FILE",tmp+"/settings.json"), patch.object(profile,"SESSIONS_HISTORY_FILE",tmp+"/history.json"), patch.object(profile,"user_settings",{}), patch.object(profile,"user_sessions_history",{}), patch.dict(state.sessions,{"a":object(),"b":object()}), patch.dict(state.session_to_user,{"a":"alice","b":"bob"}), TestClient(app) as client:
            def post(endpoint,token="a",**kwargs):
                return client.post("/api/"+endpoint,json={"session_token":token,**kwargs})
            with patch.dict(state.session_mfa_url,{"a":"pending"}):
                self.assertEqual(post("get_settings").status_code,401)
            for key,value in [("mvp.limits",{"tables":"4"}),("terminal-live",{"entries":[]}),("mvp.profiles",{"evening":{}}),("density","compact")]:
                self.assertEqual(post("save_terminal",key=key,value=value).status_code,200)
            post("save_settings",selected_rooms=["247"])
            self.assertEqual(len(post("get_settings").json()["terminal"]),4)
            self.assertEqual(post("get_settings","b").json()["terminal"],{})
            self.assertEqual(json.loads(Path(tmp+"/settings.json").read_text())["alice"]["terminal"]["density"],"compact")
            item=dict(id="sample",date="today",profit=5,total_buyin=10,total_cashes=15,tournaments_count=1,results=[dict(room="WPN",name="Daily",cost=10,cash=15,re=1,minutes=45)])
            for _ in range(2):
                self.assertEqual(post("save_session_history",session_data=item).status_code,200)
            self.assertEqual(post("get_sessions_history").json()["history"],[item])
            self.assertEqual(post("get_sessions_history","b").json()["history"],[])
            post("logout")
            self.assertEqual(post("get_settings").status_code,401)
