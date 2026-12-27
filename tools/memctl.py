#!/usr/bin/env python3
"""记忆控制面参考实现（通用版，V2）。

用法:
  memctl.py dispatch "<任务>"   一次取齐命中的对象/业务/事实/门禁
  memctl.py query "<对象>"      按 id/名称/别名查对象
  memctl.py impact "<对象>"     查对象关联的业务与门禁
  memctl.py check               注册表一致性检查
  memctl.py apply "<用户原话>"  自然语言落账：只登记待处理，不自动改事实
注册表路径: 环境变量 MEMCTL_REGISTRY，或与本文件同目录的 registry.json，
或 ../templates/control/registry.example.json（演示）。
真实注册表含设备/账号信息，不要进公开仓库；凭证永不记值。
"""
import json, os, sys
from pathlib import Path

def load():
    p = os.environ.get("MEMCTL_REGISTRY")
    candidates = [Path(p)] if p else [
        Path(__file__).with_name("registry.json"),
        Path(__file__).parent.parent / "templates/control/registry.example.json",
    ]
    for c in candidates:
        if c and c.exists():
            return json.loads(c.read_text(encoding="utf-8")), str(c)
    raise SystemExit("registry not found; set MEMCTL_REGISTRY")

def hits(text, *words):
    return any(w and w in text for w in words)

def dispatch(reg, text):
    objects = [o for o in reg.get("objects", {}).values()
               if hits(text, o.get("name", ""), *o.get("aliases", []))]
    biz_ids = {b for o in objects for b in o.get("businesses", [])}
    businesses = [b for b in reg.get("businesses", {}).values()
                  if b["id"] in biz_ids or hits(text, b.get("name", ""), *b.get("keywords", []))]
    biz_ids |= {b["id"] for b in businesses}
    gates = [g for g in reg.get("gates", {}).values()
             if biz_ids & set(g.get("applies_to", []))]
    reads = sorted({b["line_file"] for b in businesses if b.get("line_file")})
    return {"objects": objects, "businesses": businesses,
            "gates": gates, "reads": reads,
            "skills": sorted({s for b in businesses for s in b.get("skills", [])})}

def check(reg):
    errors = []
    for section in ("objects", "businesses", "facts", "gates"):
        for key, item in reg.get(section, {}).items():
            if item.get("id") != key:
                errors.append(f"{section}.{key}: id mismatch")
            if "version" in item and not isinstance(item["version"], int):
                errors.append(f"{section}.{key}: version not int")
    biz = set(reg.get("businesses", {}))
    for o in reg.get("objects", {}).values():
        for b in o.get("businesses", []):
            if b not in biz:
                errors.append(f"{o['id']}: unknown business {b}")
    return {"errors": errors,
            "objects": len(reg.get("objects", {})),
            "businesses": len(biz),
            "facts": len(reg.get("facts", {})),
            "pending": len(reg.get("pending", []))}

def main(argv):
    if len(argv) < 2:
        print(__doc__); return 2
    reg, path = load()
    cmd, arg = argv[1], " ".join(argv[2:])
    if cmd == "dispatch":
        out = dispatch(reg, arg)
    elif cmd == "query":
        out = [o for o in reg.get("objects", {}).values()
               if arg in (o["id"], o.get("name", "")) or arg in o.get("aliases", [])]
    elif cmd == "impact":
        objs = [o for o in reg.get("objects", {}).values()
                if arg in (o["id"], o.get("name", "")) or arg in o.get("aliases", [])]
        biz = {b for o in objs for b in o.get("businesses", [])}
        out = {"objects": objs, "businesses": sorted(biz),
               "gates": [g for g in reg.get("gates", {}).values()
                         if biz & set(g.get("applies_to", []))]}
    elif cmd == "check":
        out = check(reg)
    elif cmd == "apply":
        # 参考实现只登记待处理；正式版应分类后同步事实卡+线文件一处，
        # 疑问/假设/临时要求不落长期事实，冲突/授权变化先问用户。
        out = {"pending_append": arg, "registry": path,
               "note": "classify before writing; do not auto-overwrite facts"}
    else:
        print(__doc__); return 2
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0

if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
