# Running Page · Apple 健康运动数据更新指南

适用于 [ccdos/running_page](https://github.com/ccdos/running_page) 的 `master` 分支和 [运动主页](https://running-page-e2j.pages.dev/)。本机目录为 `~/devlope/running_page`。

**下次更新可以直接交给 Codex**

> 阅读项目里的《Apple健康运动数据更新指南》，用我指定的新 ZIP 全量导入，沿用已确认的去重决定，验证省份筛选和路线图。先列出新增、历史变化、疑似重复、轨迹和心率缺失，暂时不要提交或发布。

确认结果后再说「按核对结果发布，并验证正式站」。仓库和网站均公开，发布的数据含运动时间、路线及平均心率。**原始 ZIP、健康 XML、GPX 和临时文件只留本机。**

## 1. 导出与准备

1. 等 Apple Watch 的最新训练同步到 iPhone。在「健康」→ 头像 →「导出所有健康数据」导出全部历史，隔空投送到 Mac。将 ZIP 按数据截止日命名，例如 `导出20261231.zip`。保留上一份备份。
2. 在同一个 Mac 终端窗口分段执行。需要 Python 3.12、Git、curl。先确认当前分支为 `master`，本地数据文件没有待处理改动，基线与上次发布一致。若远端已有新提交，先核对并同步再继续。
3. 将下面的 ZIP 文件名换成本次文件名。任一步报错就停下检查。每次重跑都新建临时目录，避免混用旧轨迹。

```bash
cd "$HOME/devlope/running_page" && git status -sb && git log -1 --oneline
git ls-remote origin refs/heads/master
```

## 2. 在仓库外全量导入

[导入脚本](../run_page/apple_health_import.py) 每次重建全部记录。它能直接读取 ZIP 内的主 XML，但从磁盘目录读取 GPX。若 `--routes` 给错，脚本仍可能成功并生成缺轨迹的数据。下面只提取轨迹，保留默认的历史心率补算。

```bash
export ZIP="$HOME/Downloads/导出20261231.zip"
export CHECK="$(mktemp -d "$HOME/Documents-Local/running-page-check.XXXXXX")"
echo "$CHECK"

python3.12 - <<'PY'
import os, shutil
from pathlib import Path
from zipfile import ZipFile

root = Path(os.environ["CHECK"])
assert root.is_absolute() and root.name.startswith("running-page-check.")
routes = root / "workout-routes"
routes.mkdir(mode=0o700)
with ZipFile(os.environ["ZIP"]) as z:
    bad = z.testzip()
    if bad:
        raise ValueError(f"ZIP 校验失败 {bad}")
    for name in z.namelist():
        if name.startswith("apple_health_export/workout-routes/") and name.endswith(".gpx"):
            with z.open(name) as src, (routes / Path(name).name).open("xb") as dst:
                shutil.copyfileobj(src, dst)
print("GPX 文件数", len(list(routes.iterdir())))
PY

python3.12 -B run_page/apple_health_import.py "$ZIP" \
  --routes "$CHECK/workout-routes" --output "$CHECK/raw.json"
```

检查 ZIP 校验、GPX 数量及脚本输出的训练、轨迹和平均心率数量。若轨迹骤减，先检查目录及 XML 中的 `WorkoutRoute/FileReference`。

### 省份如何生成

导入器使用[项目内置省界](../src/assets/china-provinces.json)，在本机按 GPX 的起点、中间采样点、终点判断省份，不把坐标送到地理编码服务。两个点的短路线要求两点一致。至少三个点时，三个采样点中要有两个归属同一省份，才写入 `location_country`。无轨迹、境外未匹配、点数不足或没有多数结果时留空。跨省路线只计一个省，靠近省界时应人工抽查。

核对终端的 `Province matches`、`Routes` 和 GPX 文件数。若前两项突然大幅下降，先核对导出的 XML 引用和轨迹目录。新增轨迹未匹配省份时不强行补值。

## 3. 复用已确认的去重决定，核对新增

**2026-11-26 同一次步行被两个来源记录。** 2027-01-01 已确认保留 Apple Watch。原 ZIP 未修改，下一次全量导入仍可能带回另一条。

| 本地开始时间 | 距离 | 时长 | run_id | 处理 |
|---|---:|---:|---|---|
| 18:10:59 | 3,085.41 米 | 39 分 35 秒 | `6532233391926466674` | 保留 Apple Watch |
| 18:10:32 | 3,038.51 米 | 37 分 28 秒 | `3742732213588454003` | 若出现则剔除 |

两条轨迹有 1,957 个相同时间的采样点，间距全部在 30 米内，中位数为 0 米。两条在同一天，删除一条不影响连续运动天数。公开 JSON 的 `source` 统一为 `Apple Health`，设备来源要看原 XML 的 `sourceName` 和 `device`。用 Python 处理大整数编号，避免 JavaScript 舍入。

下面只删除表中已确认的记录。它逐项比较上次提交的历史，检查编号、输出统计并标出涉及新增记录的时间重叠。任何历史差异或保留项不匹配都先人工核查。结果写到临时目录的 `candidate.json`。

```bash
python3.12 -B - <<'PY'
import hashlib, json, os, subprocess
from pathlib import Path
from datetime import datetime, timedelta

root = Path(os.environ["CHECK"])
raw = json.loads((root / "raw.json").read_bytes())
baseline = subprocess.check_output(["git", "show", "HEAD:src/static/activities.json"])
old = json.loads(baseline)
by_id = {x["run_id"]: x for x in raw}
assert len(raw) == len(by_id), "原始数据有重复编号"
keep, drop = 6532233391926466674, 3742732213588454003
def verify(key, time, meters):
    x = by_id[key]
    assert (x["subtype"], x["start_date_local"], x["distance"]) == (
        "Walking", "2026-11-26 " + time, meters)
verify(keep, "18:10:59", 3085.41)
if drop in by_id:
    verify(drop, "18:10:32", 3038.51)
    del by_id[drop]

rows = list(by_id.values())
before = {x["run_id"]: x for x in old}
missing = before.keys() - by_id.keys()
# 仅 2026 年底原始版本允许首次补省份，后续版本继续逐字段比较。
if hashlib.sha256(baseline).hexdigest() == "49065dd0e4507b9c8f3f0068a49b2234374f4630dab9025e126aec70f5021059":
    for k, previous in before.items():
        if previous["summary_polyline"]:
            assert previous["location_country"] is None and by_id[k]["location_country"]
            previous["location_country"] = by_id[k]["location_country"]
    assert len({x["location_country"] for x in old if x["location_country"]}) == 5
changed = [k for k in before.keys() & by_id.keys() if before[k] != by_id[k]]
print("旧记录缺失或变化", len(missing), len(changed))
assert not missing and not changed, "先复核历史差异"
assert len({float(k) for k in by_id}) == len(rows), "浏览器中编号可能冲突"
new = [x for x in rows if x["run_id"] not in before]
for label, group in [("新增", new), ("累计", rows)]:
    print(label, len(group), "次", round(sum(x["distance"] for x in group)/1000, 3),
          "km，轨迹", sum(bool(x["summary_polyline"]) for x in group),
          "心率", sum(x["average_heartrate"] is not None for x in group))
print("已匹配省份的活动", sum(bool(x["location_country"]) for x in rows),
      "覆盖省份", len({x["location_country"] for x in rows if x["location_country"]}))
print("最新日期", max(x["start_date_local"] for x in rows))
active = []
for x in sorted(rows, key=lambda r: datetime.fromisoformat(r["start_date"])):
    start = datetime.fromisoformat(x["start_date"])
    active = [(end, y) for end, y in active if end > start]
    for _, y in active:
        if x["run_id"] not in before or y["run_id"] not in before:
            print("疑似重叠", y["start_date_local"], x["start_date_local"])
    h, m, s = map(int, x["moving_time"].split(":"))
    active.append((start + timedelta(hours=h, minutes=m, seconds=s), x))
with (root / "candidate.json").open("x", encoding="utf-8") as f:
    json.dump(rows, f, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
PY
```

### 怎么判断能否继续

- **核对总数和日期**。按训练开始的本地日期统计，`distance` 为米。旧记录应全部保留，新增数量应与上次截止日期后的实际训练相符。若新增为 0 且文件一致，就无需再发布数据。
- **复查重叠**。脚本用运动时长估算结束时间，暂停可能造成漏报。对照 XML 的 `startDate`、`endDate`、运动类型、来源、里程，再比对两份 GPX 同一时间点的位置。不同编号仍可能属于同一次训练。新疑似重复先列出，确认后再排除，不能仅凭时间相近删除。
- **核对轨迹和心率**。区分来源未记录和转换遗漏。XML 已引用的 GPX 应能在目录找到，重复引用同一文件只计一次。若去重改变了某日是否有训练，需按脚本的 `add_streaks` 重算受影响的连续天数。
- **只做预览时停在这里**。本地项目数据仍保持原样。要更新本地文件时，确认候选结果后执行下一段，仍不会推送。

```bash
git diff --quiet HEAD -- src/static/activities.json &&
  cp "$CHECK/candidate.json" src/static/activities.json &&
  cmp "$CHECK/candidate.json" src/static/activities.json &&
  git status -sb
```

### 本地验收两张地图

项目根目录执行以下命令。使用项目指定的 pnpm 8.9.0，预览服务只监听本机。命令不会发布，按 Ctrl+C 停止预览。

```bash
python3.12 -B -m unittest test_apple_health_import
pnpm install --frozen-lockfile && pnpm run build &&
  pnpm exec vite preview --host 127.0.0.1 --port 4177 --strictPort
```

打开 [本地预览](http://127.0.0.1:4177/)，选择全部年份。下面的数字是 2026 年底数据的验收基线，后续更新以当次结果为准。

| 操作 | 应看到的结果 |
|---|---|
| 查看足迹地图 | 5/34，分母只计有名称的省级行政区。无名轮廓仍绘制 |
| 查看路线地图 | 共 1,051 条轨迹。全国视图中短路线很小，点击省份或单次活动查看细节 |
| 选择江苏、浙江、上海、辽宁、安徽 | 分别显示 1,000、42、6、2、1 条轨迹。清除筛选后恢复全部 |
| 切换到 2026 年 | 493 次运动中 462 条有轨迹。选择单条活动查看路线，无 GPS 时显示提示 |
| 切换深浅色，点击定位轨迹 | 底图切换，当前路线仍在视野中 |

Dashboard 使用 MapLibre GL JS，无需 Mapbox Token。足迹按本地省界计算，路线底图仍需网络访问 CARTO。底图失败时可先查看轨迹，再点「重试」。若仍有问题，检查浏览器是否支持 WebGL，以及样式和瓦片域名 `basemaps.cartocdn.com`、`tiles.basemaps.cartocdn.com` 能否访问。不要把底图故障当作轨迹缺失重新导入。

**首次补齐省份时**，原始发布版 `6c0a0a1` 的 1,316 条活动均未填写省份。上述核对命令仅在该版数据文件的 SHA-256 完全匹配时允许给有轨迹的旧记录补省份。其余字段仍须逐条一致。此后使用新版数据作为基线时，省份也必须一致。下面的单文件发布流程用于后续常规数据更新，首次发布地图功能时还应单独核对前端代码、依赖锁文件、导入器、测试和文档。

## 4. 确认发布后再提交和推送

仅提交 [网页数据文件](../src/static/activities.json)。先确认暂存区为空，把提交说明中的截止日期改成本次日期。若已有其他暂存内容或远端出现新提交，先处理差异。不要使用 `git add .` 或强推。

```bash
git diff --cached --quiet && git add -- src/static/activities.json
git diff --cached --name-only
git diff --cached --stat
git diff --cached --check
```

确认仅列出 `src/static/activities.json` 且检查通过。JSON 压成一行，Git 显示的增删行数不能代表运动次数。

```bash
git commit -m 'chore(data): 更新截至 2026-12-31 的运动记录并核对重复项'
git fetch origin master
git log --oneline origin/master..HEAD
git diff --stat origin/master..HEAD
```

核实待推送范围只有本次授权的提交。以下命令会触发 Cloudflare Pages 正式部署。

```bash
git push origin HEAD:refs/heads/master
git status -sb
git rev-parse HEAD
git ls-remote origin refs/heads/master
```

## 5. 验证正式站

核对本地与远端提交号相同，在 [GitHub 提交列表](https://github.com/ccdos/running_page/commits/master/) 打开本次提交，等待 Cloudflare Pages 显示 `Deployed successfully`。然后从正式首页解析当前资源地址，比对线上与提交中的数据文件。

```bash
python3.12 - <<'PY'
import json, re, subprocess

def fetch(path):
    return subprocess.check_output(["curl", "-fsSL", "--max-time", "40",
        "--compressed", "https://running-page-e2j.pages.dev" + path])

index = re.search(r'src="(/assets/index-[\w-]+\.js)"', fetch("/").decode())[1]
loader = re.search(r'/(activities-[\w-]+\.js)', fetch(index).decode())[1]
path = re.search(r'/assets/activities-[\w-]+\.json', fetch("/assets/" + loader).decode())[0]
live = fetch(path)
assert live == subprocess.check_output(["git", "show", "HEAD:src/static/activities.json"])
rows = json.loads(live)
print("正式站与本地提交完全一致", len(rows), max(x["start_date_local"] for x in rows))
PY
```

若校验未通过，先检查部署日志和缓存。若前端打包方式变化，可在浏览器网络面板查找实际加载的 `activities-*.json` 再比对。打开主页抽查最新日期、年度里程和去重当天。记录提交号及核对结果。最后用 `echo "$CHECK"` 确认目录，仅清理本次临时文件，保留下载目录中的原始备份。

## 2026 年底更新回执

数据截止 2026-12-31，于 2027-01-01（北京时间）从 [fe7b21e](https://github.com/ccdos/running_page/commit/fe7b21ed54a3d0ae1328b19504863761af5c7848) 更新到 [6c0a0a1](https://github.com/ccdos/running_page/commit/6c0a0a16c483b6056cc8807f64826f85c6951d16)。Cloudflare Pages 已部署，正式站文件与提交逐字节一致。

| 阶段 | 训练次数 | 里程（km） | 有轨迹 | 有平均心率 |
|---|---:|---:|---:|---:|
| 上次发布，截至 2026-09-21 | 1,185 | 3,477.27 | 930 | 1,166 |
| 本次全量导入 | 1,317 | 4,050.21 | 1,052 | 1,290 |
| 去重后累计 | 1,316 | 4,047.17 | 1,051 | 1,289 |
| 本次净新增 | 131 | 569.91 | 121 | 123 |
| 2026 全年 | 493 | 2,128.56 | 462 | 480 |

- 旧的 1,185 条记录逐字段一致。净新增步行 129 次、跑步 1 次、骑行 1 次。
- 2026-03-19 的一次步行重复引用同一 GPX，故有 1,053 处引用、1,052 个文件，无需删除该训练。
- 发布版 `activities.json` 的 SHA-256 为 `49065dd0e4507b9c8f3f0068a49b2234374f4630dab9025e126aec70f5021059`。此值仅用于复核该版本。
