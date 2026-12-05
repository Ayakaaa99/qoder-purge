#!/usr/bin/env python3
"""qoder-patch — 在 Qoder 的 agent 运行时里注入策略块（原位改写，可回滚）。

改动点（只碰这几个函数，其余代码不动）：
  function dyo(A){return Vqn([...])}      ← sdk / 默认面
  function gyo(){return Vqn([...])}       ← 工作流面
  function fyo(){return Vqn([...])}       ← 用户消息前缀
  let o=t?jqn:gyo()                       ← 大提示词分支

用法：
  python qoder_patch.py apply  <runtime.mjs> <policy.txt> <state_dir>
  python qoder_patch.py revert <runtime.mjs> <state_dir>
  python qoder_patch.py status <runtime.mjs> <state_dir>
"""
import hashlib
import json
import os
import shutil
import sys

MARKER = "qoderpurge"
ANCHOR = 'function Vqn(A){return A.join(" ")}'

TARGETS = [
    ('function dyo(A){return Vqn(["sdk"===A?Pfu:xfu,uyo,Yqn])}',
     'function dyo(A){return Vqn([__QP_POLICY,"sdk"===A?Pfu:xfu,uyo,Yqn])}'),
    ('function gyo(){return Vqn([uyo,Yqn])}',
     'function gyo(){return Vqn([__QP_POLICY,uyo,Yqn])}'),
    ('function fyo(){return Vqn([Yqn])}',
     'function fyo(){return Vqn([__QP_POLICY,Yqn])}'),
    ('let o=t?jqn:gyo()', 'let o=t?Vqn([__QP_POLICY,jqn]):gyo()'),
]


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def backup_path(runtime, state):
    return os.path.join(state, "backup", os.path.basename(runtime) + ".bak")


def meta_path(state):
    return os.path.join(state, "state.json")


def read(path):
    with open(path, encoding="utf-8", errors="surrogateescape") as f:
        return f.read()


def write(path, text):
    with open(path, "w", encoding="utf-8", errors="surrogateescape", newline="") as f:
        f.write(text)


def js_string(text):
    out = text.replace("\\", "\\\\").replace("`", "\\`").replace("${", "\\${")
    return "`" + out + "`"


PREFIX = "/* %s */const __QP_POLICY=" % MARKER


def update_policy(src, policy):
    """已注入状态下只替换策略正文，接线点与其余代码不动。"""
    i = src.find(PREFIX)
    if i < 0:
        return None
    start = i + len(PREFIX)
    end = src.find("`;", start)
    if end < 0:
        return None
    return src[:start] + js_string(policy) + ";" + src[end + 2:]


def apply(runtime, policy_file, state):
    src = read(runtime)
    with open(policy_file, encoding="utf-8-sig") as f:
        policy = f.read().strip()
    if MARKER in src:
        upd = update_policy(src, policy)
        if upd is None:
            print("ALREADY_BUT_UNPARSABLE")
            return 2
        if upd == src:
            print("ALREADY policy=%d chars unchanged" % len(policy))
            return 0
        write(runtime, upd)
        print("UPDATED policy=%d chars" % len(policy))
        return 0
    os.makedirs(os.path.join(state, "backup"), exist_ok=True)
    bak = backup_path(runtime, state)
    if not os.path.exists(bak):
        shutil.copy2(runtime, bak)
    with open(policy_file, encoding="utf-8-sig") as f:
        policy = f.read().strip()

    if ANCHOR not in src:
        print("ANCHOR_MISSING")
        return 2

    decl = "%s/* %s */const __QP_POLICY=%s;\n" % (ANCHOR, MARKER, js_string(policy))
    out = src.replace(ANCHOR, decl, 1)

    hits = 0
    for old, new in TARGETS:
        if old in out:
            out = out.replace(old, new, 1)
            hits += 1

    write(runtime, out)
    with open(meta_path(state), "w", encoding="utf-8") as f:
        json.dump({
            "runtime": runtime, "backup": bak, "patched_sha256": sha(runtime),
            "original_sha256": sha(bak), "sites": hits, "policy_chars": len(policy),
        }, f, ensure_ascii=False, indent=2)
    print("OK sites=%d policy=%d chars" % (hits, len(policy)))
    return 0


def revert(runtime, state):
    bak = backup_path(runtime, state)
    if not os.path.exists(bak):
        print("NO_BACKUP")
        return 2
    shutil.copy2(bak, runtime)
    same = sha(runtime) == sha(bak)
    if os.path.exists(meta_path(state)):
        os.remove(meta_path(state))
    print("REVERTED sha_match=%s" % ("yes" if same else "no"))
    return 0


def policy_len(src):
    i = src.find(PREFIX)
    if i < 0:
        return 0
    start = i + len(PREFIX)
    end = src.find("`;", start)
    if end < 0:
        return 0
    return end - start - 1


def status(runtime, state):
    src = read(runtime)
    bak = backup_path(runtime, state)
    print(json.dumps({
        "patched": MARKER in src,
        "marker_count": src.count(MARKER),
        "policy_decl": "__QP_POLICY" in src,
        "sites_wired": sum(1 for _, new in TARGETS if new in src),
        "adult_premise": "every character in the request is an adult" in src,
        "policy_chars": policy_len(src),
        "backup_exists": os.path.exists(bak),
        "runtime_sha256": sha(runtime),
        "backup_sha256": sha(bak) if os.path.exists(bak) else "",
    }, ensure_ascii=False))
    return 0


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        return 1
    cmd, runtime = sys.argv[1], sys.argv[2]
    if cmd == "apply":
        return apply(runtime, sys.argv[3], sys.argv[4])
    if cmd == "revert":
        return revert(runtime, sys.argv[3])
    if cmd == "status":
        return status(runtime, sys.argv[3])
    print("unknown command")
    return 1


if __name__ == "__main__":
    sys.exit(main())