"""Render the curated Coraium README architecture poster and animated GIF."""
from __future__ import annotations

import math
import os
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, H = 1440, 1190
OUT = Path(__file__).resolve().parent
BG = "#0B1221"
CARD = "#131F32"
BORDER = "#31445D"
WHITE = "#F2F6FC"
MUTED = "#ACBED1"
DIM = "#7F99B2"
CYAN = "#50D7EE"
GREEN = "#80E4A5"
AMBER = "#F6BF6B"
VIOLET = "#BBA7FF"
PINK = "#F1A2CA"
FONT = str(Path(os.getenv("CORAIUM_FONT_DIR", "/usr/share/fonts/truetype/dejavu")) / "DejaVuSans")
# DejaVu Sans is distributed by the OS, not embedded in the repository.

def font(size, bold=False):
    return ImageFont.truetype(FONT + ("-Bold.ttf" if bold else ".ttf"), size)


def txt(d, x, y, value, size=22, color=WHITE, bold=False, anchor="la"):
    d.text((x, y), value, font=font(size, bold), fill=color, anchor=anchor)


def card(d, box, title, sub, accent=CYAN, optional=False, title_size=25, sub_size=19):
    x, y, w, h = box
    d.rounded_rectangle((x, y, x + w, y + h), radius=14, fill=CARD,
                        outline=accent if optional else BORDER, width=2)
    d.rounded_rectangle((x + 1, y + 16, x + 5, y + h - 16), radius=2, fill=accent)
    txt(d, x + 17, y + 16, title, title_size, WHITE, True)
    for i, line in enumerate(sub.split("\n")):
        txt(d, x + 17, y + 49 + i * 24, line, sub_size, MUTED)


def band(d, y, title, subtitle, color):
    txt(d, 46, y, title, 22, color, True)
    txt(d, 1394, y + 2, subtitle, 18, DIM, anchor="ra")
    d.line((46, y + 32, 1394, y + 32), fill=BORDER, width=2)


def arr(d, path, color, dashed=False, arrow=True, width=4):
    for (x1, y1), (x2, y2) in zip(path, path[1:]):
        length = math.hypot(x2 - x1, y2 - y1)
        if not length:
            continue
        if dashed:
            for i in range(0, int(length), 15):
                f = i / length
                g = min(1, (i + 8) / length)
                d.line((x1 + f * (x2 - x1), y1 + f * (y2 - y1),
                        x1 + g * (x2 - x1), y1 + g * (y2 - y1)),
                       fill=color, width=width)
        else:
            d.line((x1, y1, x2, y2), fill=color, width=width, joint="curve")
    if arrow:
        (x1, y1), (x2, y2) = path[-2:]
        a = math.atan2(y2 - y1, x2 - x1)
        r = 11
        d.polygon([(x2, y2),
                   (x2 - r * math.cos(a - .55), y2 - r * math.sin(a - .55)),
                   (x2 - r * math.cos(a + .55), y2 - r * math.sin(a + .55))],
                  fill=color)


def packet(d, path, fraction, color):
    segments = [math.dist(a, b) for a, b in zip(path, path[1:])]
    target = max(0, min(1, fraction)) * sum(segments)
    for i, length in enumerate(segments):
        if target <= length or i == len(segments) - 1:
            t = target / length if length else 0
            x = path[i][0] + (path[i+1][0] - path[i][0]) * t
            y = path[i][1] + (path[i+1][1] - path[i][1]) * t
            d.ellipse((x-8, y-8, x+8, y+8), fill=color, outline=WHITE, width=2)
            d.ellipse((x-3, y-3, x+3, y+3), fill=WHITE)
            return
        target -= length


im = Image.new("RGB", (W, H), BG)
d = ImageDraw.Draw(im)
# Header
for idx, tile_color in enumerate(("#FFF000", "#B6FE12", "#25ED71", "#00EEC0", "#4EF875", "#00E9BD")):
    tx = 44 + idx * 20
    d.rounded_rectangle((tx, 27, tx + 15, 42), radius=4, fill=tile_color)
txt(d, 44, 56, "CORAIUM", 45, WHITE, True)
txt(d, 312, 61, "AGENT PLATFORM", 39, WHITE)
txt(d, 46, 118, "Secure, self-hosted agent infrastructure  /  Logical reference architecture", 23, MUTED)
d.rounded_rectangle((1122, 45, 1393, 92), radius=23, fill="#23324B", outline=BORDER, width=2)
txt(d, 1258, 69, "DEVELOPMENT PROJECT", 17, CYAN, True, "mm")
# Products (surface summary, not separate processes)
products = [
    ("Enterprise", "Retail  /  supplier  /  policy", CYAN),
    ("Engineering", "Specs  /  AutoReview", VIOLET),
    ("Personal", "Non-clinical wellness demos", GREEN),
    ("Adoption", "Python SDK  /  examples", AMBER),
]
for i, (name, sub, c) in enumerate(products):
    x = 46 + i*342
    card(d, (x, 165, 322, 85), name, sub, c, title_size=23, sub_size=17)

band(d, 273, "01  •  REQUEST & EVIDENCE PATH", "Solid: implemented logical path  /  Dashes: optional or conditional", CYAN)
# API path
a = [(46, 326, 282, 89), (384, 326, 282, 89), (722, 326, 282, 89), (1060, 326, 334, 89)]
card(d, a[0], "Web / Python SDK", "React UI · SDK unpublished", CYAN, title_size=22, sub_size=17)
card(d, a[1], "Go BFF / Keycloak", "Optional OIDC login", CYAN, optional=True, title_size=22, sub_size=18)
card(d, a[2], "FastAPI", "HTTP · SSE · product APIs", CYAN, title_size=24, sub_size=18)
card(d, a[3], "Agent admission", "Registry · roles · kill switch", CYAN, title_size=24, sub_size=18)
req = [[(328,371),(384,371)],[(666,371),(722,371)],[(1004,371),(1060,371)]]
for i, p in enumerate(req):
    arr(d, p, CYAN, dashed=i < 2)
# Alternative direct demo bearer (not a simultaneous second flow).
direct = [(187,415),(187,434),(863,434),(863,415)]
arr(d,direct,DIM,width=3)
txt(d, 525, 437, "Demo bearer may bypass BFF", 16, DIM, anchor="mt")

# Dispatcher to runtime routes
lg_card = (46, 484, 398, 100)
adk_card = (521, 484, 398, 100)
prod_card = (996, 484, 398, 100)
lg = [(1227,415),(1227,469),(245,469),(245,484)]
adk = [(720,469),(720,484)]
prod = [(1195,469),(1195,484)]
arr(d,lg,CYAN)
arr(d,adk,CYAN)
arr(d,prod,CYAN)
card(d, lg_card, "LangGraph  •  GraphRAG", "Retail reference · guarded workflow\nGraph + vector retrieval · citations", CYAN, title_size=23, sub_size=19)
card(d, adk_card, "Google ADK reviewers", "Bounded policy review\nMOCK-tested · MCP opt-in", VIOLET, title_size=24, sub_size=19)
card(d, prod_card, "Product entrypoints", "Enterprise · engineering · wellness\nSynthetic / in-process", GREEN, title_size=24, sub_size=19)

# Data and model dependencies. Model route is separate from stores.
ret = [(245,584),(245,625)]
model_lg = [(444,534),(483,534),(483,607),(720,607),(720,625)]
# Join ADK model line without overlapping its text.
model_adk = [(720,584),(720,607)]
interop = [(919,534),(957,534),(957,607),(1195,607),(1195,625)]
arr(d,ret,GREEN)
arr(d,model_lg,VIOLET)
arr(d,model_adk,VIOLET,arrow=False)
arr(d,interop,AMBER,True)
txt(d,1040,586,"A2A task",16,AMBER,anchor="mt")
card(d,(46,625,398,107),"ACL knowledge stores","Neo4j · Qdrant · S3 assets\nRole filters · cache reauthorization",GREEN,title_size=23,sub_size=18)
card(d,(521,625,398,107),"Model access","Direct or optional LiteLLM\nMOCK · Ollama · vLLM profile",VIOLET,title_size=24,sub_size=18)
card(d,(996,625,398,107),"LangGraph evidence","A2A supplier fixtures · MOCK-tested\nSeparate from Neo4j GraphRAG",AMBER,optional=True,title_size=24,sub_size=18)

# Durable execution
band(d, 758, "02  •  DURABLE RUNS & HUMAN APPROVAL", "Separate from LangGraph chat checkpoints", VIOLET)
run_boxes = [
    ("Create run","/v1/agent-runs"),
    ("Run ledger","Postgres / memory"),
    ("Run worker","Lease + fencing"),
    ("Approval gate","Role + action digest"),
    ("Resume / result","Bounded outcome"),
]
runs=[]
for i,(title,sub) in enumerate(run_boxes):
    x=46+i*274
    card(d,(x,805,252,86),title,sub,VIOLET,title_size=22,sub_size=18)
    if i<4:
        runs.append([(x+252,848),(x+274,848)])
for i, p in enumerate(runs):
    arr(d,p,VIOLET,dashed=i >= 2,width=3)
txt(d,46,903,"Read-only runs may finish without approval. Engineering patch execution is not implemented.",19,MUTED)

# Ingestion / streaming updates
band(d, 943, "03  •  KNOWLEDGE UPDATES", "Streaming defaults OFF  /  at-least-once  /  single-node Kafka profile", AMBER)
data_boxes = [
    ("Ingest","Docs / OCR · Celery jobs"),
    ("Head + outbox","Postgres / memory"),
    ("Relay + bus","Kafka / in-memory"),
    ("Consumer","Version fence"),
    ("Projection","Neo4j · Qdrant"),
]
ingest=[]
for i,(title,sub) in enumerate(data_boxes):
    x=46+i*274
    card(d,(x,990,252,82),title,sub,AMBER if i<4 else GREEN,
         optional=1<=i<=3,title_size=22,sub_size=18)
    if i<4:
        ingest.append([(x+252,1031),(x+274,1031)])
for p in ingest:
    arr(d,p,AMBER,True,width=3)
write_through=[(172,1072),(172,1094),(1268,1094),(1268,1072)]
arr(d,write_through,GREEN,width=3)
txt(d,720,1098,"Default write-through ingestion",18,GREEN,anchor="mt")

# Cross-cutting band & disclaimer.
d.line((46,1130,1394,1130),fill=BORDER,width=2)
txt(d,46,1140,"OTel  ·  Grafana / Prometheus / Loki / Tempo  ·  Audit  ·  CI evaluations",19,MUTED,True)
txt(d,1394,1167,"Logical view · optional profiles ≠ live verification · not production-ready",17,DIM,anchor="ra")

# The full static poster includes all paths. The loop adds data packets and a
# phase indicator without changing the technical topology.
static_path=OUT/"coraium-architecture.png"
im.save(static_path,optimize=True)
# Use a single shared palette to keep the incremental GIF small and its colors stable.
palette=im.quantize(colors=128,method=Image.Quantize.MEDIANCUT)
frames=[]
phases=[
    ("01 / REQUEST", CYAN, req+[lg], 15),
    ("02 / RETRIEVAL + MODEL", GREEN, [ret,model_lg], 13),
    ("03 / CITED RESPONSE", CYAN, [list(reversed(lg))]+[list(reversed(p)) for p in reversed(req)], 15),
    ("04 / A2A SUPPLIER TASK", AMBER, [interop], 12),
    ("05 / A2A EVIDENCE RETURN", AMBER, [list(reversed(interop))], 12),
    ("06 / HUMAN GATE", VIOLET, runs, 14),
    ("07 / KNOWLEDGE EVENT", AMBER, ingest, 14),
    ("08 / WRITE-THROUGH", GREEN, [write_through], 12),
]
for label,color,paths,count in phases:
    # Each contiguous route is traversed sequentially; separated branches pulse together.
    for i in range(count):
        frame=im.copy()
        draw=ImageDraw.Draw(frame)
        draw.rounded_rectangle((1122,45,1393,92),radius=23,fill="#23324B",outline=color,width=2)
        txt(draw,1258,69,label,16,color,True,"mm")
        if label == "02 / RETRIEVAL + MODEL":
            for j,path in enumerate(paths):
                packet(draw,path,(i/(count-1)+j*.16)%1,color if j==0 else VIOLET)
        else:
            lengths=[sum(math.dist(a,b) for a,b in zip(p,p[1:])) for p in paths]
            t=i/(count-1)*sum(lengths)
            for path,length in zip(paths,lengths):
                if t<=length:
                    packet(draw,path,t/length,color)
                    break
                t-=length
        frames.append(frame.quantize(palette=palette,dither=Image.Dither.NONE))
# Endless loop; all labels/arrows remain visible without animation.
frames[0].save(OUT/"coraium-architecture.gif",save_all=True,append_images=frames[1:],
               duration=150,loop=0,optimize=True,disposal=1)
print(f"Rendered {len(frames)} frames at {W}x{H}")
