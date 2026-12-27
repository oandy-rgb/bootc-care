"""測試 bootc-evidence，主要用 2026-12 的黑屏案例。

資料來源：
- dnf-2026-12-12.txt、dnf-2026-12-13.txt：GitHub Actions 建置 48923127315（好）和
  49053521269（壞）的 dnf 交易紀錄。兩次的基底映像相同。
- kf6-kcoreaddons 6.32.0：不在交易紀錄裡，版本依當時筆電上的觀察填入。
- 「undefined symbol」那行 log 是模擬的，但符號是真的：比對 Fedora 的 kf6-kio 6.33.0-2 和
  kf6-kcoreaddons 6.32.0-1 得到。拿到筆電的真實 log 後應該換掉。
"""

import importlib.machinery
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).parent
loader = importlib.machinery.SourceFileLoader("evidence", str(HERE.parent / "files/usr/bin/bootc-evidence"))
loader_spec = importlib.util.spec_from_loader("evidence", loader)
ev = importlib.util.module_from_spec(loader_spec)
loader.exec_module(ev)

BASE_FINISHED, OWN_BUILD = 1_000_000, 2_000_000
SYMBOL = ("_ZNK7KFormat14formatByteSizeEdiNS_17BinaryUnitDialectENS_15BinarySizeUnitsE"
          "6QFlagsINS_20ByteSizeFormatOptionEE")


def parse_dnf(path):
    """回傳 (原本就在基底的套件, 這次裝上的套件)。"""
    base, installed = {}, {}
    for line in path.read_text().splitlines():
        fields = line.split()
        if fields[0] == "replacing":
            name, arch, evr = fields[1:4]
            base[name, arch] = evr
        else:
            name, arch, evr, source = fields[:4]
            (base if source == "@System" else installed)[name, arch] = evr
    return base, installed


def tsv(base, own):
    rows = [(n, a, e, BASE_FINISHED - 1) for (n, a), e in base.items() if (n, a) not in own]
    rows += [(n, a, e, OWN_BUILD) for (n, a), e in own.items()]
    return "".join("\t".join(map(str, r)) + "\n" for r in sorted(rows))


def write_case(folder, good_log):
    _, good_own = parse_dnf(HERE / "fixtures/dnf-2026-12-12.txt")
    base, bad_own = parse_dnf(HERE / "fixtures/dnf-2026-12-13.txt")
    base["kf6-kcoreaddons", "x86_64"] = "0:6.32.0-1.fc45"
    raw = Path(folder) / "raw"
    raw.mkdir()

    def side(checksum):
        return {"checksum": checksum * 64, "image": "ghcr.io/example/laptop:latest", "digest": "",
                "version": "45", "revision": "same", "timestamp": OWN_BUILD, "booted": False,
                "kernel": "", "base_image": "aurora", "base_finished": BASE_FINISHED,
                "local_changes": {}, "unlocked": "none", "boot": checksum * 32}

    noise = {"t": 9.6, "kind": "服務失敗", "src": "systemd",
             "msg": "Failed to start systemd-remount-fs.service"}
    crash = {"t": 14.2, "kind": "函式庫不相容", "src": "plasmalogin",
             "msg": f"symbol lookup error: /lib64/libKF6KIOWidgets.so.6: undefined symbol: {SYMBOL}"}
    lines = lambda es: "".join(json.dumps(e) + "\n" for e in es)
    (raw / "meta.json").write_text(json.dumps({
        "collected_at": "", "chosen_by_user": True, "minutes": 10,
        "bad": side("b"), "good": side("a"), "gaps": []}))
    (raw / "etc.json").write_text(json.dumps(
        {"modified": [], "added": [], "removed": [], "unreadable": 0}))
    (raw / "packages-good.tsv").write_text(tsv(base, good_own))
    (raw / "packages-bad.tsv").write_text(tsv(base, bad_own))
    (raw / "log-good.jsonl").write_text(lines([noise] if good_log else []))
    (raw / "log-bad.jsonl").write_text(lines([noise, crash, {**crash, "t": 15.0}]))


class Case001(unittest.TestCase):
    def report(self, good_log=True):
        with tempfile.TemporaryDirectory() as d:
            write_case(d, good_log)
            return ev.render(d).read_text()

    def test_points_at_own_layer_not_upstream(self):
        text = self.report()
        self.assertIn("兩版的基底版本相同", text)
        self.assertIn("換掉了 118 個原本由基底提供的套件", text)  # 升級 117 個、降級 1 個

    def test_finds_kde_split(self):
        text = self.report()
        self.assertIn("**`kf6-*`**（原本都是 6.32.0），**分屬基底和自己那層**", text)
        self.assertIn("6.32.0（1 個，基底）：`kf6-kcoreaddons.x86_64`", text)

    def test_shows_trigger_candidate(self):
        self.assertIn("| `fcitx5-qt6.x86_64` | 0:5.1.16-1.fc45 | 0:5.1.17-2.fc45 |", self.report())

    def test_key_log_first_and_merged(self):
        text = self.report()
        self.assertIn(f"×2 **plasmalogin** `symbol lookup error: /lib64/libKF6KIOWidgets.so.6: "
                      f"undefined symbol: {SYMBOL}`", text)
        self.assertNotIn("systemd-remount-fs", text)

    def test_says_when_there_is_no_good_log(self):
        text = self.report(good_log=False)
        self.assertIn("沒有好版的 log 可比", text)
        self.assertLess(text.index("undefined symbol"), text.index("systemd-remount-fs"))


class Rules(unittest.TestCase):
    def test_redact(self):
        text = ev.redact("/var/home/alice/x 192.168.1.20 K3S_TOKEN=abc password: hunter2")
        for secret in ("alice", "192.168.1.20", "abc", "hunter2"):
            self.assertNotIn(secret, text)

    def test_log_cannot_break_report_format(self):
        self.assertEqual(ev.code("a\n## 標題 `x`"), "`a ## 標題 'x'`")

    def test_ignores_selinux_permissive(self):
        self.assertIsNone(ev.classify("avc:  denied  { read } permissive=1", 5))
        self.assertEqual(ev.classify("avc:  denied  { read } permissive=0", 5), "被 SELinux 擋下")

    def test_default_pair(self):
        new, old, older = ({"checksum": c * 64, "timestamp": t} for c, t in (("c", 3), ("b", 2), ("a", 1)))
        self.assertEqual(ev.choose_pair([old, new, older], None, None), (new, old))
        older["booted"] = True  # 已經退回舊版
        self.assertEqual(ev.choose_pair([old, new, older], None, None), (new, older))
        with self.assertRaises(ev.Stop):
            ev.choose_pair([new], None, None)


class BootCheck(unittest.TestCase):
    def entry(self, src, msg):
        return {"src": src, "msg": msg, "t": 1.0, "kind": ev.classify(msg, 6)}

    def test_black_screen_is_a_failure(self):
        e = self.entry("plasma-login-greeter", f"symbol lookup error: undefined symbol: {SYMBOL}")
        self.assertEqual(ev.login_errors([e]), [e])

    def test_unrelated_crash_does_not_reject_the_update(self):
        for e in (self.entry("systemd-coredump", "Process 1 (node-22) of user 1000 dumped core."),
                  self.entry("steam", "undefined symbol: foo"),
                  self.entry("kwin_wayland", "Failed to start something")):
            self.assertEqual(ev.login_errors([e]), [])


class Status(unittest.TestCase):
    def test_backup_never_succeeded(self):
        with mock.patch.object(ev, "run", return_value=(True, "LoadState=loaded\nResult=success\n", "")), \
                mock.patch.object(ev, "BACKUP_STAMP", Path("/nonexistent")):
            self.assertEqual(ev.backup_item(0)["level"], "bad")

    def test_backup_age(self):
        with tempfile.NamedTemporaryFile("w+") as f, mock.patch.object(ev, "BACKUP_STAMP", Path(f.name)):
            f.write("1000\n")
            f.flush()
            for result, now, level in (("success", 2000, "ok"), ("success", 1000 + 4 * 86400, "bad"),
                                       ("exit-code", 2000, "bad")):
                with mock.patch.object(ev, "run", return_value=(True, f"LoadState=loaded\nResult={result}\n", "")):
                    self.assertEqual(ev.backup_item(now)["level"], level)


if __name__ == "__main__":
    unittest.main()
