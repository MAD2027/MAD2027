"""docs/images/topic_flow.svg 를 만든다. 토픽 표(docs/INTERFACES.md)가 바뀌면 이 파일의 좌표·이름을 고치고 다시 실행한다.

    python3 docs/images/topic_flow.py docs/images/topic_flow.svg

PNG 는 SVG 를 브라우저로 열어 저장하거나 Playwright 로 찍는다 (한글 글꼴이 필요하다).
"""

import sys

W, H = 2070, 1110
C = {  # 단계별 색 (채움, 테두리)
    "drv": ("#f1f3f5", "#868e96"), "per": ("#e7f0ff", "#3b6fd8"), "fus": ("#f1e8ff", "#7b4bd1"),
    "ctl": ("#fff1e3", "#d9770f"), "sys": ("#e8f6ee", "#2f9e5e"), "hw": ("#fafafa", "#495057"),
}
out = []
def esc(s): return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
def text(x, y, s, size=15, weight=400, fill="#212529", anchor="start"):
    out.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{fill}" text-anchor="{anchor}">{esc(s)}</text>')
def box(x, y, w, h, kind, lines, dashed=False, r=10):
    f, s = C[kind]
    da = ' stroke-dasharray="7 5"' if dashed else ""
    out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{f}" stroke="{s}" stroke-width="2"{da}/>')
    ty = y + 24
    for i, ln in enumerate(lines):
        size, wt, col = (16, 700, "#212529") if i == 0 else (13, 400, "#495057")
        text(x + 12, ty, ln, size, wt, col)
        ty += 21 if i == 0 else 18
    return (x, y, w, h)
def topic(x, y, w, name, note="", kind="per", star=False, live=False):
    _, s = C[kind]
    da = "" if live else ' stroke-dasharray="5 4"'
    out.append(f'<rect x="{x}" y="{y}" width="{w}" height="32" rx="16" fill="#ffffff" stroke="{s}" stroke-width="1.6"{da}/>')
    label = ("★ " if star else "") + name
    text(x + 14, y + 21, label, 14, 700 if live else 600, "#212529")
    if note:
        text(x + w - 12, y + 21, note, 12, 400, "#6c757d", "end")
    return (x, y, w, 32)
def R(b): return (b[0] + b[2], b[1] + b[3] / 2)
def L(b): return (b[0], b[1] + b[3] / 2)
def arrow(p, q, live=False, color="#868e96", label=None):
    (x1, y1), (x2, y2) = p, q
    dx = max(20, (x2 - x1) / 2)
    da = "" if live else ' stroke-dasharray="6 4"'
    col = "#343a40" if live else color
    out.append(f'<path d="M{x1},{y1} C{x1+dx},{y1} {x2-dx},{y2} {x2-2},{y2}" fill="none" stroke="{col}" stroke-width="{2.2 if live else 1.5}"{da} marker-end="url(#{"al" if live else "ad"})"/>')
def path(d, live=False, label=None, lx=0, ly=0):
    da = "" if live else ' stroke-dasharray="6 4"'
    col = "#343a40" if live else "#868e96"
    out.append(f'<path d="{d}" fill="none" stroke="{col}" stroke-width="{2.2 if live else 1.5}"{da} marker-end="url(#{"al" if live else "ad"})"/>')
    if label: text(lx, ly, label, 12, 600, "#495057")

# 제목·범례
text(30, 42, "MAD2027 토픽 흐름도", 26, 800)
text(310, 42, "docs/INTERFACES.md 기준 · 2026-12-19", 15, 400, "#6c757d")
lx = 1150
out.append(f'<rect x="{lx}" y="14" width="900" height="44" rx="8" fill="#ffffff" stroke="#dee2e6"/>')
out.append(f'<rect x="{lx+14}" y="26" width="34" height="20" rx="4" fill="#fff" stroke="#495057" stroke-width="2"/>'); text(lx+56, 41, "구현된 노드", 13)
out.append(f'<rect x="{lx+150}" y="26" width="34" height="20" rx="4" fill="#fff" stroke="#495057" stroke-width="2" stroke-dasharray="6 4"/>'); text(lx+192, 41, "아직 없는 노드(약속만)", 13)
out.append(f'<path d="M{lx+350},36 h40" stroke="#343a40" stroke-width="2.2" marker-end="url(#al)"/>'); text(lx+398, 41, "사용 중 토픽", 13)
out.append(f'<path d="M{lx+490},36 h40" stroke="#868e96" stroke-width="1.5" stroke-dasharray="6 4" marker-end="url(#ad)"/>'); text(lx+538, 41, "초안 토픽", 13)
text(lx+620, 41, "★ 융합 필수 입력", 13, 700, "#7b4bd1")
text(lx+760, 41, "Hz = 발행 주기", 13, 400, "#6c757d")

# 열 제목
heads = [(30, "센서·드라이버 (외부 패키지)"), (300, "드라이버 토픽"), (575, "인지 노드"), (780, "인지 토픽"),
         (1075, "판단"), (1290, "판단 토픽"), (1570, "제어"), (1780, "제어 토픽 · 차량")]
for x, s in heads: text(x, 92, s, 15, 700, "#495057")
out.append('<line x1="20" y1="102" x2="2050" y2="102" stroke="#dee2e6" stroke-width="1.5"/>')

# 팀 레인 배경
for y, h, s in [(112, 190, "GPS"), (322, 190, "카메라"), (532, 120, "라이다")]:
    out.append(f'<rect x="20" y="{y}" width="1030" height="{h}" rx="12" fill="#f8f9fa" stroke="none"/>')

# ── GPS ──
d_gps = box(30, 125, 240, 86, "drv", ["SMC-2000 RTK GPS", "nmea_navsat_driver · /dev/gps", "RTK 보정: 수신기 내장 LTE"])
d_imu = box(30, 225, 240, 62, "drv", ["iAHRS IMU", "/dev/imu · 드라이버 GPS 팀"])
t_fix = topic(300, 120, 240, "/gps/fix", "~5Hz", "drv")
t_vel = topic(300, 160, 240, "/gps/vel", "~5Hz", "drv")
t_nmea = topic(300, 200, 240, "/gps/nmea_sentence", "GGA 원문", "drv")
t_imu = topic(300, 250, 240, "/imu/data", "~100Hz", "drv")
for t in (t_fix, t_vel, t_nmea): arrow(R(d_gps), L(t))
arrow(R(d_imu), L(t_imu))
n_gps = box(575, 140, 170, 120, "per", ["GPS 팀 노드", "위치 추정·RTK 판정", "TF map→odom", "→base_link", "(미구현)"], dashed=True)
for t in (t_fix, t_vel, t_nmea, t_imu): arrow(R(t), L(n_gps))
t_ego = topic(780, 120, 255, "/ego_state", "20Hz", star=True)
t_q = topic(780, 160, 255, "/gps/quality", "RTK·HDOP")
t_route = topic(780, 200, 255, "/gps/route", "한 번 발행")
t_tf = topic(780, 250, 255, "/tf", "static TF 는 사용 중", live=True)
for t in (t_ego, t_q, t_route, t_tf): arrow(R(n_gps), L(t))

# ── 카메라 ──
d_cam = box(30, 370, 240, 62, "drv", ["See3CAM_CU31", "usb_cam · /dev/camera"])
t_img = topic(300, 335, 240, "/camera/image_raw", "30Hz", "drv")
t_imgc = topic(300, 375, 240, "/camera/…/compressed", "녹화·앱", "drv")
t_info = topic(300, 415, 240, "/camera/camera_info", "30Hz", "drv")
for t in (t_img, t_imgc, t_info): arrow(R(d_cam), L(t))
n_cam = box(575, 345, 170, 100, "per", ["카메라 팀 노드", "차선·신호등·정지선", "(미구현)"], dashed=True)
for t in (t_img, t_info): arrow(R(t), L(n_cam))
t_lane = topic(780, 330, 255, "/camera/lane_info", "~30Hz", star=True)
t_tl = topic(780, 370, 255, "/camera/traffic_light")
t_sl = topic(780, 410, 255, "/camera/stop_line")
t_dbg = topic(780, 460, 255, "/camera/debug_image/…", "→ 앱")
for t in (t_lane, t_tl, t_sl, t_dbg): arrow(R(n_cam), L(t))

# ── 라이다 ──
d_lid = box(30, 552, 240, 80, "drv", ["Ouster OS1-32", "ouster_ros · 1024x20", "lidar_link"])
t_pts = topic(300, 545, 240, "/ouster/points", "20Hz", "drv")
t_pkt = topic(300, 590, 240, "/ouster/…packets", "→ 녹화", "drv")
for t in (t_pts, t_pkt): arrow(R(d_lid), L(t))
n_lid = box(575, 545, 170, 80, "per", ["라이다 팀 노드", "장애물 검출", "(미구현)"], dashed=True)
arrow(R(t_pts), L(n_lid))
t_obs = topic(780, 545, 255, "/lidar/obstacles", "20Hz", star=True)
t_flt = topic(780, 590, 255, "/lidar/points_filtered", "→ 앱")
for t in (t_obs, t_flt): arrow(R(n_lid), L(t))

# ── 판단 ──
n_fus = box(1075, 190, 190, 330, "fus", ["fusion_node", "골격 구현 · fuse() 비어 있음", "", "입력 7개 구독", "★ /ego_state", "★ /camera/lane_info", "★ /lidar/obstacles",
                                        "  /gps/quality", "  /gps/route (transient_local)", "  /camera/traffic_light", "  /camera/stop_line", "", "필수 3개가 0.2 s 안에", "모두 들어와야 융합"])
ins = [t_ego, t_q, t_route, t_lane, t_tl, t_sl, t_obs]
for i, t in enumerate(ins):
    arrow(R(t), (1075, 215 + i * 45))
t_beh = topic(1290, 250, 255, "/fusion/behavior_state", "상태 변화", "fus")
t_ref = topic(1290, 310, 255, "/planning/reference_path", "20Hz", "fus")
arrow(R(n_fus), L(t_beh)); arrow(R(n_fus), L(t_ref))
text(1290, 370, "w·GPS 경로 + (1−w)·차선 경로", 12, 400, "#6c757d")
text(1290, 388, "w 는 /gps/quality 로 정한다", 12, 400, "#6c757d")

# ── 제어 ──
n_ctl = box(1570, 215, 180, 140, "ctl", ["제어 팀 제어기", "경로 추종·속도 제어", "직접 구독도 함:", "/ego_state, lane_info,", "/lidar/obstacles", "(미구현)"], dashed=True)
arrow(R(t_beh), (1570, 250)); arrow(R(t_ref), (1570, 300))
t_dbgc = topic(1785, 195, 260, "/control/debug", "→ 앱·지표", "ctl")
t_cmd = topic(1785, 245, 260, "/control/cmd", "≥10Hz", "ctl", live=True)
arrow((1750, 240), L(t_dbgc)); arrow((1750, 270), L(t_cmd), live=True)
n_drv = box(1785, 380, 260, 70, "ctl", ["control_driver", "구현됨 · 0.3 s 끊기면 정지"])
path("M1915,277 V378", live=True)
n_ard = box(1785, 490, 260, 62, "hw", ["아두이노 (조향·구동)", "firmware/ · 시리얼"])
path("M1915,450 V488", live=True, label="시리얼", lx=1925, ly=474)
t_vs = topic(1570, 400, 180, "/vehicle/state", "20Hz↑", "ctl")
arrow((1785, 425), R(t_vs))
path("M1660,400 V357")
text(1570, 452, "→ GPS 팀(바퀴 속도), 앱", 12, 400, "#6c757d")
text(1570, 470, "control_driver 발행 예정", 12, 400, "#6c757d")

# ── 하단: 시스템·앱·시뮬레이션·기록 ──
out.append('<rect x="20" y="680" width="2030" height="410" rx="12" fill="#fbfcfd" stroke="#dee2e6"/>')
text(36, 710, "시스템 · 앱 · 시뮬레이션 · 기록", 17, 800, "#2f9e5e")
s_all = box(30, 735, 240, 56, "sys", ["모든 노드", "NodeStatus 1Hz 이상"])
t_st = topic(300, 747, 240, "/system/status", "1Hz↑", "sys", live=True)
arrow(R(s_all), L(t_st), live=True)
s_mon = box(575, 725, 230, 56, "sys", ["system_monitor", "노드 상태·연산 장치 자원 집계"])
s_tm = box(575, 795, 230, 56, "sys", ["topic_monitor", "외부 드라이버 주기 감시"])
arrow(R(t_st), L(s_mon), live=True)
path("M575,823 H420 V781", live=True)
text(575, 872, "watched_topics.yaml 이 아직 비어 있음", 12, 400, "#6c757d")

t_rd = topic(880, 725, 230, "/robot_description", "한 번", "sys", live=True)
text(880, 775, "통합 런치 (viewer:=true)", 12, 400, "#6c757d")
s_app = box(1150, 715, 280, 150, "sys", ["앱 (Lichtblick)", "foxglove_bridge :8765", "받는 것: /robot_description,", "/system/status, /ego_state,", "/control/debug, 디버그 영상·점군,", "/fusion/behavior_state …"])
arrow(R(t_rd), (1150, 741), live=True)

s_sim = box(1510, 715, 250, 110, "sys", ["mad_sim (sim_bridge)", "source:=sim / hil · 골격", "시뮬레이터 미연결", "센서 토픽·/vehicle/state 대체"])
path("M2045,261 H2058 V770 H1764", live=True, label="source:=sim 이면 /control/cmd 를 시뮬레이터가 받음", lx=1700, ly=700)
t_gt = topic(1800, 790, 230, "/sim/ground_truth", "", "sys")
arrow((1760, 806), L(t_gt))

s_rec = box(30, 925, 260, 86, "sys", ["./mad record", "record_topics.yaml + fusion_inputs", "→ bags/ 에 mcap (--raw: 원본)"])
s_bag = box(340, 935, 170, 62, "sys", ["bags/*.mcap", "MAD_BAG_DIR"])
arrow(R(s_rec), L(s_bag), live=True)
s_met = box(560, 925, 270, 86, "sys", ["mad_metrics", "/control/debug, /ego_state 읽음", "+ /sim/ground_truth 비교 예정"])
arrow(R(s_bag), L(s_met), live=True)
s_rep = box(880, 935, 200, 62, "sys", ["지표 보고서", "CSV · JSON"])
arrow(R(s_met), L(s_rep), live=True)
text(30, 1050, "주의: 카메라·GPS·라이다 팀 폴더는 아직 README 만 있다. 그래서 인지 토픽과 판단 토픽은 메시지와 약속(docs/INTERFACES.md)만 있고 발행하는 노드는 없다.", 14, 600, "#c92a2a")
text(30, 1072, "지금 실제로 오가는 토픽은 /control/cmd → control_driver, /system/status, /tf(static), /robot_description 이다.", 14, 400, "#495057")

svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="'WenQuanYi Zen Hei', sans-serif">
<defs>
<marker id="al" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="#343a40"/></marker>
<marker id="ad" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="#868e96"/></marker>
</defs>
<rect width="100%" height="100%" fill="#ffffff"/>
{chr(10).join(out)}
</svg>'''
with open(sys.argv[1], "w", encoding="utf-8") as fh:
    fh.write(svg)
