import pytest
from pycli import Field
from pycli.utils import args2dict
from pydantic import BaseModel
from typing import List, Dict, Any

class Config(BaseModel):
    arg0 : int = Field(aliases=["-a0"])
    arg1 : float
    arg2 : bool = Field(aliases=["-a2"])

#################### Test Field ####################

class TestField:

    @pytest.mark.parametrize(
        "args, expected",
        [
            (
                ["--arg0", "5", "--arg1", "6.2", "--arg2"],
                {
                    "arg0" : "5",
                    "arg1" : "6.2",
                    "arg2" : True
                }
            ),
            (
                ["-a0", "5", "--arg1", "6.2", "--arg2"],
                {
                    "arg0" : "5",
                    "arg1" : "6.2",
                    "arg2" : True
                }
            ),
            (
                ["--arg0", "5", "--arg1", "6.2", "-a2"],
                {
                    "arg0" : "5",
                    "arg1" : "6.2",
                    "arg2" : True
                }
            ),
            (
                ["-a0", "5", "--arg1", "6.2", "-a2"],
                {
                    "arg0" : "5",
                    "arg1" : "6.2",
                    "arg2" : True
                }
            )
        ]
    )
    def test_aliases(self, args : List[str], expected : Dict[str, Any]):
        r = args2dict(Config, args)
        assert r == expected, f"Expected result to be {expected}, but {r} found."
