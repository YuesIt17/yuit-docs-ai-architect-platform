"""Render Coraium's proposed AWS + Cloudflare target architecture.

This is a documentation illustration, not deployment configuration.
Requires Pillow and DejaVu Sans fonts.
"""
from __future__ import annotations

import math
import os
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, H = 1600, 1440
OUT = Path(__file__).resolve().parent
BG = "#0B1221"
VPC = "#101B2D"
PANEL = "#111D30"
CARD = "#17263A"
BORDER = "#354C64"
WHITE = "#F2F6FC"
MUTED = "#B6C7D9"
DIM = "#8DA4BC"
CYAN = "#50D7EE"
GREEN = "#80E4A5"
AMBER = "#F6BF6B"
VIOLET = "#BBA7FF"
ORANGE = "#FF9D67"
FONT_DIR = Path(os.getenv("CORAIUM_FONT_DIR", "/usr/share/fonts/truetype/dejavu"))


def font(size, bold=False):
    return ImageFont.truetype(str(FONT_DIR / ("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf")), size)


def txt(d, x, y, value, size=22, color=WHITE, bold=False, anchor="la"):
    d.text((x, y), value, font=font(size, bold), fill=color, anchor=anchor)


def card(d, box, title, sub, accent=CYAN, optional=False, title_size=24, sub_size=19):
    x, y, w, h = box
    d.rounded_rectangle((x, y, x + w, y + h), radius=13, fill=CARD,
                        outline=accent if optional else BORDER, width=2)
    d.rounded_rectangle((x + 1, y + 13, x + 5, y + h - 13), radius=2, fill=accent)
    txt(d, x + 15, y + 13, title, title_size, WHITE, True)
    for i, line in enumerate(sub.split("\n")):
        txt(d, x + 15, y + 45 + i * 23, line, sub_size, MUTED)


def band(d, y, title, subtitle, color, x0=64, x1=1199):
    txt(d, x0, y, title, 23, color, True)
    txt(d, x1, y + 3, subtitle, 17, DIM, anchor="ra")
    d.line((x0, y + 32, x1, y + 32), fill=BORDER, width=2)


def arr(d, path, color, dashed=False, arrow=True, width=4):
    for (x1, y1), (x2, y2) in zip(path, path[1:]):
        length = math.hypot(x2 - x1, y2 - y1)
        if not length:
            continue
        if dashed:
            for i in range(0, int(length), 14):
                a, b = i / length, min(1, (i + 8) / length)
                d.line((x1 + a * (x2-x1), y1 + a * (y2-y1),
                        x1 + b * (x2-x1), y1 + b * (y2-y1)), fill=color, width=width)
        else:
            d.line((x1, y1, x2, y2), fill=color, width=width)
    if arrow:
        (x1, y1), (x2, y2) = path[-2:]
        a = math.atan2(y2-y1, x2-x1)
        r = 12
        d.polygon([(x2,y2), (x2-r*math.cos(a-.54),y2-r*math.sin(a-.54)),
                   (x2-r*math.cos(a+.54),y2-r*math.sin(a+.54))], fill=color)


def packet(d, path, fraction, color):
    lengths = [math.dist(a, b) for a,b in zip(path,path[1:])]
    target = max(0, min(1, fraction))*sum(lengths)
    for i, length in enumerate(lengths):
        if target <= length or i == len(lengths)-1:
            t = target/length if length else 0
            x = path[i][0]+(path[i+1][0]-path[i][0])*t
            y = path[i][1]+(path[i+1][1]-path[i][1])*t
            d.ellipse((x-10,y-10,x+10,y+10),fill=color,outline=WHITE,width=2)
            d.ellipse((x-3,y-3,x+3,y+3),fill=WHITE)
            return
        target -= length


im = Image.new("RGB",(W,H),BG)
d = ImageDraw.Draw(im)
# Brand and explicit target label.
for i, color in enumerate(("#FFF000","#B6FE12","#25ED71","#00EEC0","#4EF875","#00E9BD")):
    d.rounded_rectangle((44+i*20,24,59+i*20,39), radius=4, fill=color)
txt(d,44,52,"CORAIUM",46,WHITE,True)
txt(d,320,58,"TARGET ARCHITECTURE",39,WHITE)
txt(d,46,109,"Proposed hybrid agent platform   /   Cloudflare edge + AWS private data plane + model gateway",23,MUTED)
d.rounded_rectangle((1210,43,1556,91),radius=23,fill="#392D35",outline=AMBER,width=2)
txt(d,1383,67,"PROPOSED  •  NOT DEPLOYED",17,AMBER,True,"mm")
# Products (not services).
for i,(title,sub,color) in enumerate([
    ("Enterprise Intelligence","Retail · supplier · compliance",CYAN),
    ("Engineering Intelligence","Agentic SDLC · OpenSpec · AutoReview",VIOLET),
    ("Personal Intelligence","Non-clinical wellness evidence",GREEN),
    ("Open Source & Adoption","SDK · examples · integrations",AMBER),
]):
    card(d,(44+i*383,153,362,82),title,sub,color,title_size=22,sub_size=16)
# Cloudflare edge. The inference service is deliberately in a different column.
band(d,253,"01  •  EDGE & INGRESS","Proposed internet-facing path  /  API responses are not CDN-cached",ORANGE,44,1556)
edge_boxes=[
    (44,301,325,86),(400,301,369,86),(800,301,332,86),
]
card(d,edge_boxes[0],"Clients","Web / mobile-ready API · SDK",CYAN,title_size=24,sub_size=18)
card(d,edge_boxes[1],"Cloudflare edge","DNS · CDN · WAF · rate limits",ORANGE,optional=True,title_size=24,sub_size=18)
card(d,edge_boxes[2],"Worker + Tunnel","Edge routing · private origin",ORANGE,optional=True,title_size=24,sub_size=18)
edge_paths=[[(369,344),(400,344)],[(769,344),(800,344)]]
for p in edge_paths:
    arr(d,p,ORANGE)
# Separate AWS private VPC and managed-provider boundary.
d.rounded_rectangle((44,418,1219,1325),radius=19,fill=VPC,outline="#406585",width=3)
d.rounded_rectangle((1235,418,1556,1325),radius=19,fill=PANEL,outline=AMBER,width=2)
# Inbound logical request over Tunnel, with connector hosted inside AWS.
entry=[(966,387),(966,401),(236,401),(236,480)]
arr(d,entry,ORANGE)
txt(d,600,403,"Private origin over Cloudflare Tunnel",17,ORANGE,anchor="mt")
txt(d,338,432,"AWS REGION",26,WHITE,True)
txt(d,1200,438,"Private VPC · EKS + managed data · multi-AZ target",18,CYAN,anchor="ra")
# Control plane.
ctrl=[(64,480,345,93),(442,480,345,93),(820,480,379,93)]
card(d,ctrl[0],"Ingress / Go BFF","cloudflared · Keycloak / OIDC\nSession & request identity",CYAN,title_size=23,sub_size=18)
card(d,ctrl[1],"FastAPI / platform API","Chat · agents · runs · products\nREST / SSE",CYAN,title_size=23,sub_size=18)
card(d,ctrl[2],"Agent control plane","Registry · dispatcher · flags\nTenant, scopes, quotas & policy",CYAN,title_size=23,sub_size=18)
control_paths=[[(409,526),(442,526)],[(787,526),(820,526)]]
for p in control_paths:
    arr(d,p,CYAN)
# Control -> registered runtimes, not to the interop dependency.
rt=[(64,623,263,96),(350,623,263,96),(636,623,263,96),(922,623,277,96)]
r_main=[(1010,573),(1010,599),(195,599),(195,623)]
r_prod=[(1010,599),(1060,599),(1060,623)]
r_adk=[(767,599),(767,623)]
arr(d,r_main,CYAN); arr(d,r_prod,CYAN); arr(d,r_adk,CYAN)
card(d,rt[0],"LangGraph","Domain agents · GraphRAG\nScoped MCP tools",CYAN,title_size=24,sub_size=17)
card(d,rt[1],"A2A protocol","Scoped tasks · Agent Cards\nStatus · evidence artifacts",AMBER,optional=True,title_size=23,sub_size=17)
card(d,rt[2],"Google ADK","Engineering & governance\nScoped MCP tools",VIOLET,title_size=24,sub_size=17)
card(d,rt[3],"Product runtimes","Bounded deterministic\nproduct workflows",GREEN,title_size=21,sub_size=17)
# A2A is a peer protocol, not a central broker or third runtime.
# Request ADK -> LangGraph and return LangGraph -> ADK illustrate one task.
a2a_task=[[(636,654),(613,654)],[(350,654),(327,654)]]
a2a_result=[[(327,691),(350,691)],[(613,691),(636,691)]]
for p in a2a_task+a2a_result:
    arr(d,p,AMBER,True,width=3)
# Retrieval, model policy, self-hosted inference.
ret=[(195,719),(195,764)]
model_lg=[(252,719),(252,741),(614,741),(614,764)]
model_adk=[(767,719),(767,741),(614,741)]
arr(d,ret,GREEN)
arr(d,model_lg,VIOLET)
arr(d,model_adk,VIOLET,arrow=False)
dep=[(64,764,345,100),(442,764,345,100),(820,764,379,100)]
card(d,dep[0],"Authorized retrieval","Graph + vector · provenance\nCache / ACL recheck",GREEN,title_size=23,sub_size=18)
card(d,dep[1],"LiteLLM gateway","Approved aliases · virtual keys\nBudgets · metering · failover",VIOLET,title_size=23,sub_size=18)
card(d,dep[2],"Private inference","Ollama CPU / vLLM GPU\nIsolated model node pools",VIOLET,title_size=23,sub_size=18)
local=[(787,814),(820,814)]
arr(d,local,VIOLET)
# Managed inference: opt-in external route from platform policy, through gateway.
# This panel is outside the private VPC, including Bedrock's managed endpoint.
txt(d,1255,442,"MANAGED INFERENCE",22,AMBER,True)
txt(d,1255,476,"Optional • policy-gated egress",17,MUTED)
provider_specs=[
    (502,"Cloudflare Workers AI","Managed inference API\nNew provider adapter",ORANGE),
    (623,"Amazon Bedrock","Approved AWS model route\nManaged service endpoint",AMBER),
    (744,"Other model APIs","Opt-in provider only\nNo automatic cloud fallback",DIM),
]
for y,title,sub,color in provider_specs:
    card(d,(1274,y,263,104),title,sub,color,optional=True,title_size=19,sub_size=17)
# Draw explicit egress branch and policy annotation outside cards.
egress=[(614,864),(614,889),(1249,889),(1249,554),(1274,554)]
bedrock=[(1249,675),(1274,675)]
other=[(1249,796),(1274,796)]
arr(d,egress,AMBER,True);arr(d,bedrock,AMBER,True);arr(d,other,AMBER,True)
txt(d,909,871,"Explicit egress authorization · minimize context",17,AMBER,anchor="mt")
# Provider cautions, clearly readable on static diagram.
d.rounded_rectangle((1261,937,1537,1168),radius=14,fill="#1D293A",outline=BORDER,width=2)
txt(d,1277,955,"Policy boundary",22,AMBER,True)
for i,line in enumerate([
    "Closed mode stays local.",
    "Cloud routes are opt-in.",
    "No raw secrets / private",
    "records by default.",
    "Fail closed on denial.",
    "Verify task and model fit.",
]):
    txt(d,1277,997+i*24,line,18,MUTED)
txt(d,1398,1205,"Outside application VPC",17,DIM,anchor="mt")
# Data plane and durable execution are separate flows.
band(d,916,"02  •  DURABLE EXECUTION","Independent of chat checkpoints  /  approval where required",VIOLET)
rboxes=[(64+i*286,962,263 if i<3 else 277,88) for i in range(4)]
rlabels=[
    ("Create / ledger","Postgres (RDS target)"),
    ("Leased worker","Idempotency · fencing"),
    ("Approval gate","Human · scope · digest"),
    ("Resume / result","Bounded effect · audit"),
]
run_paths=[]
for i,(title,sub) in enumerate(rlabels):
    card(d,rboxes[i],title,sub,VIOLET,title_size=22,sub_size=17)
    if i<3:
        x=rboxes[i][0]+rboxes[i][2]; nx=rboxes[i+1][0]
        run_paths.append([(x,1006),(nx,1006)])
for i,p in enumerate(run_paths):
    arr(d,p,VIOLET,dashed=i>=1,width=3)
txt(d,64,1062,"No automatic production writes; isolated patch execution remains a future capability.",17,MUTED)
band(d,1100,"03  •  KNOWLEDGE & EVENT PLANE","At-least-once delivery  /  permission and version fences",GREEN)
data_boxes=[(64+i*230,1147,211 if i<4 else 215,101) for i in range(5)]
data_labels=[
    ("Ingestion","OCR · S3 objects\nCelery / Redis"),
    ("Head + outbox","RDS · atomic commit\nOutbox relay"),
    ("Amazon MSK","Kafka events\nMulti-AZ target"),
    ("Consumer","Python enrichment\nIdempotent fence"),
    ("Graph + vector","Neo4j / Qdrant\nProtected indexes"),
]
data_paths=[]
for i,(title,sub) in enumerate(data_labels):
    card(d,data_boxes[i],title,sub,GREEN if i in (0,4) else AMBER,optional=i==2,title_size=20,sub_size=16)
    if i<4:
        x=data_boxes[i][0]+data_boxes[i][2]; nx=data_boxes[i+1][0]
        data_paths.append([(x,1197),(nx,1197)])
for p in data_paths:
    arr(d,p,GREEN,width=3)
# Show the indexed evidence returning to the authorized retrieval service.
evidence_path=[(1091,1248),(1091,1257),(54,1257),(54,814),(64,814)]
arr(d,evidence_path,GREEN,True,width=3)
txt(d,64,1265,"Private RDS / MSK / graph stores; S3 through a VPC endpoint; tenant-aware retrieval, backups & retention.",17,MUTED)
txt(d,64,1291,"Target managed services are design choices, not deployed resources. Self-hosted Helm / Compose remains supported.",17,DIM)
# Cross-cutting control and evidence.
d.rounded_rectangle((44,1341,1556,1416),radius=15,fill="#16263B",outline=BORDER,width=2)
txt(d,64,1351,"PLATFORM ENGINEERING",17,CYAN,True)
txt(d,64,1380,"Terraform · Helm · ECR · CI/CD · autoscaling",17,WHITE)
txt(d,544,1351,"SECURITY & RESILIENCE",17,GREEN,True)
txt(d,544,1380,"IRSA · Vault / ESO · KMS · NetworkPolicy · DR",17,WHITE)
txt(d,1056,1351,"OBSERVABILITY & QUALITY",17,VIOLET,True)
txt(d,1056,1380,"OTel · LGTM · evals · audit · cost",17,WHITE)

im.save(OUT/"coraium-target-architecture.png",optimize=True)
palette=im.quantize(colors=128,method=Image.Quantize.MEDIANCUT)
frames=[]
phases=[
    ("01 / EDGE REQUEST",ORANGE,edge_paths+[entry]+control_paths,18),
    ("02 / AGENT ADMISSION",CYAN,[r_main],14),
    ("03 / RETRIEVAL + LOCAL MODEL",GREEN,[ret,model_lg,local],16),
    ("04 / OPT-IN WORKERS AI",AMBER,[model_lg,egress],22),
    ("05 / A2A: ADK TO LANGGRAPH",AMBER,a2a_task,12),
    ("06 / A2A: EVIDENCE RETURN",AMBER,a2a_result,12),
    ("07 / DURABLE APPROVAL",VIOLET,run_paths,14),
    ("08 / KAFKA KNOWLEDGE UPDATE",GREEN,data_paths+[evidence_path],22),
    ("09 / CITED RESPONSE",CYAN,[list(reversed(r_main))]+
        [list(reversed(p)) for p in reversed(control_paths)]+
        [list(reversed(entry))]+[list(reversed(p)) for p in reversed(edge_paths)],20),
]
for label,color,paths,count in phases:
    lengths=[sum(math.dist(a,b) for a,b in zip(p,p[1:])) for p in paths]
    for i in range(count):
        frame=im.copy()
        q=ImageDraw.Draw(frame)
        q.rounded_rectangle((1210,43,1556,91),radius=23,fill="#23324B",outline=color,width=2)
        txt(q,1383,67,label,15,color,True,"mm")
        elapsed=i/(count-1)*sum(lengths)
        for path,length in zip(paths,lengths):
            if elapsed <= length:
                packet(q,path,elapsed/length,color)
                break
            elapsed-=length
        frames.append(frame.quantize(palette=palette,dither=Image.Dither.NONE))
frames[0].save(OUT/"coraium-target-architecture.gif",save_all=True,append_images=frames[1:],
               duration=140,loop=0,optimize=True,disposal=1)
print(f"Rendered {len(frames)} frames at {W}x{H}")
