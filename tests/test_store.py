import threading

from firebreak.store import Store, verify_chain


def test_concurrent_console_reads_and_engine_writes(tmp_path):
    store = Store(str(tmp_path / "inc.db"))
    inc = store.create("rules", "bad_deploy")
    errors = []
    stop = threading.Event()

    def writer(tid):
        for i in range(600):
            if stop.is_set():
                break
            try:
                store.event(inc, "tick", thread=tid, i=i)
            except Exception as e:
                errors.append(e)
                stop.set()
                break

    def reader():
        while not stop.is_set():
            try:
                store.state(inc)
                store.events(inc)
                store.incidents()
            except Exception as e:
                errors.append(e)
                stop.set()
                break

    readers = [threading.Thread(target=reader) for _ in range(8)]
    writers = [threading.Thread(target=writer, args=(i,)) for i in range(4)]
    for t in readers + writers:
        t.start()
    for t in writers:
        t.join()
    stop.set()
    for t in readers:
        t.join()

    assert not errors, errors
    assert store.state(inc) == "DETECTED"
    assert verify_chain(store.events(inc), inc)["ok"]


def test_chain_detects_tampering_truncation_and_reordering(tmp_path):
    store = Store(str(tmp_path / "tamper.db"))
    inc = store.create("rules", "tamper")
    store.event(inc, "a", v=1)
    store.event(inc, "b", v=2)
    store.event(inc, "c", v=3)
    records = store.events(inc)
    assert verify_chain(records, inc)["ok"]

    altered = [dict(r) for r in records]
    altered[1] = dict(altered[1], event=dict(altered[1]["event"], v=99))
    assert verify_chain(altered, inc)["reason"].startswith("hash mismatch")

    removed = [records[0], records[2]]
    assert verify_chain(removed, inc)["reason"] == "sequence mismatch"

    reordered = [records[0], records[2], records[1]]
    assert verify_chain(reordered, inc)["reason"] == "sequence mismatch"

    truncated = records[:-1]
    assert verify_chain(truncated, inc, trusted_head=records[-1]["hash"])["reason"].startswith("head differs")
    assert verify_chain(truncated, inc)["ok"] is True
