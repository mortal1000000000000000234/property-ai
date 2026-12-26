from tools.review import LoopCheck


def test_blocking_handler():
    source = "async def check():\n    while True:\n        print(1)\n    await projects()"
    assert LoopCheck().scan(source)[0][:3] == (2, 5, "PARK001")


def test_exits_and_nested_scopes():
    assert not LoopCheck().scan("while True:\n    if done: break")
    for body in ["for x in xs: break", "if False: break", "def inner(): return 1"]:
        assert LoopCheck().scan("while 1:\n    " + body)[0][2] == "PARK001"
    assert LoopCheck().scan("async def poll():\n    while True: await wait()")[0][2] == "PARK002"
