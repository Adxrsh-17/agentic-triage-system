import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
ASSETS.mkdir(parents=True, exist_ok=True)
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"

html_content = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<style>
  @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@500;600;700;800&family=JetBrains+Mono:wght@500;600;700&display=swap');

  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    width: 1380px;
    height: 780px;
    background: #f8fafc;
    color: #0f172a;
    font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
    display: flex;
    flex-direction: column;
    padding: 28px 40px 24px;
    position: relative;
    overflow: hidden;
  }

  .title-bar {
    text-align: center;
    margin-bottom: 34px;
    position: relative;
    z-index: 10;
  }
  .title-bar h1 {
    font-size: 26px;
    font-weight: 800;
    color: #0f172a;
    letter-spacing: -0.02em;
  }
  .title-bar p {
    font-size: 12px;
    font-weight: 600;
    color: #64748b;
    margin-top: 4px;
    font-family: 'JetBrains Mono', monospace;
  }

  .diagram-container {
    flex: 1;
    display: grid;
    grid-template-columns: 225px 285px 265px 275px;
    justify-content: space-between;
    position: relative;
    z-index: 10;
  }

  .cluster-col {
    display: flex;
    flex-direction: column;
    align-items: center;
  }
  .cluster-heading {
    font-size: 12.5px;
    font-weight: 700;
    color: #1e293b;
    text-align: center;
    margin-bottom: 14px;
    height: 20px;
    letter-spacing: 0.01em;
  }

  .card {
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 16px;
    box-shadow: 0 4px 16px rgba(15, 23, 42, 0.05);
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    text-align: center;
    padding: 14px 14px;
    position: relative;
    z-index: 2;
  }
  .card.accent-red {
    border-color: #fecaca;
    background: linear-gradient(180deg, #fff5f5 0%, #ffffff 60%);
  }
  .card.accent-purple {
    border-color: #ddd6fe;
    background: linear-gradient(180deg, #f5f3ff 0%, #ffffff 60%);
  }
  .card.accent-green {
    border-color: #bbf7d0;
    background: linear-gradient(180deg, #f0fdf4 0%, #ffffff 60%);
  }
  .card-title {
    font-size: 14.5px;
    font-weight: 700;
    color: #0f172a;
    margin-top: 6px;
    line-height: 1.22;
  }
  .card-desc {
    font-size: 10.5px;
    font-weight: 500;
    color: #64748b;
    margin-top: 4px;
    line-height: 1.35;
  }
  .mcp-pill {
    display: inline-block;
    font-family: 'JetBrains Mono', monospace;
    font-size: 9px;
    font-weight: 700;
    padding: 2px 7px;
    border-radius: 999px;
    margin-bottom: 5px;
    letter-spacing: 0.02em;
  }
  .pill-blue { background: #dbeafe; color: #1d4ed8; }
  .pill-purple { background: #ede9fe; color: #6d28d9; }
  .pill-red { background: #fee2e2; color: #b91c1c; }
  .pill-green { background: #dcfce7; color: #15803d; }

  .w-col1 { width: 210px; }
  .w-col2 { width: 280px; }
  .w-col3 { width: 255px; }
  .w-col4 { width: 265px; }

  .svg-canvas {
    position: absolute;
    top: 0;
    left: 0;
    width: 100%;
    height: 100%;
    pointer-events: none;
    z-index: 1;
  }

  .ui-mockup-frame {
    background: #090e17;
    border: 1px solid rgba(255, 255, 255, 0.15);
    border-radius: 12px;
    padding: 10px 12px;
    width: 260px;
    box-shadow: 0 8px 24px rgba(15, 23, 42, 0.18);
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .mockup-top {
    display: flex;
    justify-content: space-between;
    align-items: center;
    border-bottom: 1px solid rgba(255, 255, 255, 0.08);
    padding-bottom: 4px;
  }
  .mockup-kpis { display: flex; gap: 6px; }
  .mockup-badge {
    background: #ef4444;
    color: white;
    font-size: 10px;
    font-weight: 800;
    padding: 3px 6px;
    border-radius: 4px;
    font-family: 'JetBrains Mono', monospace;
  }
  .mockup-vitals {
    background: rgba(255, 255, 255, 0.05);
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 4px;
    padding: 4px 6px;
    font-size: 8px;
    color: #38bdf8;
    font-family: 'JetBrains Mono', monospace;
    line-height: 1.4;
  }

  .footer-bar {
    margin-top: 12px;
    padding-top: 10px;
    border-top: 1px solid #e2e8f0;
    display: flex;
    justify-content: center;
    gap: 24px;
    font-family: 'JetBrains Mono', monospace;
    font-size: 10px;
    font-weight: 600;
    color: #475569;
    position: relative;
    z-index: 10;
  }
</style>
</head>
<body>

  <div class="title-bar">
    <h1>agentic-triage-system</h1>
    <p>Host-Enforced Clinical Safety  |  3 Least-Privilege MCP Servers (mcp 2.4)  |  W3C traceparent</p>
  </div>

  <!-- SVG Connectors Layer -->
  <svg class="svg-canvas" xmlns="http://www.w3.org/2000/svg">
    <defs>
      <marker id="arrow-blue" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
        <path d="M 0 1 L 9 5 L 0 9 z" fill="#3b82f6"/>
      </marker>
      <marker id="arrow-coral" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
        <path d="M 0 1 L 9 5 L 0 9 z" fill="#f97316"/>
      </marker>
      <marker id="arrow-purple" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
        <path d="M 0 1 L 9 5 L 0 9 z" fill="#8b5cf6"/>
      </marker>
      <marker id="arrow-red" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
        <path d="M 0 1 L 9 5 L 0 9 z" fill="#dc2626"/>
      </marker>
      <marker id="arrow-green" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
        <path d="M 0 1 L 9 5 L 0 9 z" fill="#10b981"/>
      </marker>
    </defs>

    <!-- Streamlit/FastAPI -> MCP Host (down) -->
    <path d="M 145 295 L 145 480" fill="none" stroke="#f97316" stroke-width="1.8" stroke-dasharray="4,4" marker-end="url(#arrow-coral)"/>
    <text x="155" y="380" font-family="'Plus Jakarta Sans', sans-serif" font-size="10.5" font-weight="600" fill="#64748b" font-style="italic">SSE / WebSocket</text>
    <text x="155" y="395" font-family="'Plus Jakarta Sans', sans-serif" font-size="10" font-weight="600" fill="#0f172a">Complaint &amp; Vitals</text>

    <!-- Host -> triage-context (top mid) -->
    <path d="M 250 530 L 315 530 L 315 245 L 368 245" fill="none" stroke="#8b5cf6" stroke-width="1.8" stroke-dasharray="4,4" marker-end="url(#arrow-purple)"/>
    <text x="275" y="236" font-family="'JetBrains Mono', monospace" font-size="8.5" font-weight="700" fill="#6d28d9">LLM-visible</text>

    <!-- Host -> LLM Reasoning (bottom mid) -->
    <path d="M 250 570 L 368 570" fill="none" stroke="#3b82f6" stroke-width="1.8" stroke-dasharray="4,4" marker-end="url(#arrow-blue)"/>

    <!-- triage-context -> LLM Reasoning (down) -->
    <path d="M 510 385 L 510 475" fill="none" stroke="#8b5cf6" stroke-width="1.8" stroke-dasharray="4,4" marker-end="url(#arrow-purple)"/>
    <text x="518" y="432" font-family="'JetBrains Mono', monospace" font-size="8.5" font-weight="600" fill="#6d28d9">&lt;untrusted&gt;</text>

    <!-- Host deterministic call -> triage-rules (routed cleanly above headings) -->
    <path d="M 250 190 L 328 190 L 328 106 L 732 106 L 732 215 L 748 215" fill="none" stroke="#dc2626" stroke-width="1.8" stroke-dasharray="5,4" marker-end="url(#arrow-red)"/>
    <text x="530" y="99" text-anchor="middle" font-family="'JetBrains Mono', monospace" font-size="8.5" font-weight="700" fill="#b91c1c">deterministic · raw text only · zero secrets</text>

    <!-- LLM Reasoning -> Consensus Floor -->
    <path d="M 650 545 L 748 545" fill="none" stroke="#3b82f6" stroke-width="1.8" stroke-dasharray="4,4" marker-end="url(#arrow-blue)"/>

    <!-- triage-rules -> Consensus Floor (down) -->
    <path d="M 885 360 L 885 455" fill="none" stroke="#dc2626" stroke-width="1.8" stroke-dasharray="4,4" marker-end="url(#arrow-red)"/>
    <text x="893" y="410" font-family="'JetBrains Mono', monospace" font-size="8.5" font-weight="600" fill="#b91c1c">fail-closed ESI 2</text>

    <!-- Consensus -> HITL Gate -->
    <path d="M 1015 495 L 1052 495 L 1052 215 L 1072 215" fill="none" stroke="#10b981" stroke-width="1.8" stroke-dasharray="4,4" marker-end="url(#arrow-green)"/>

    <!-- HITL Gate -> triage-handoff (down) -->
    <path d="M 1207 280 L 1207 320" fill="none" stroke="#10b981" stroke-width="1.8" stroke-dasharray="4,4" marker-end="url(#arrow-green)"/>

    <!-- triage-handoff -> Final UI (down) -->
    <path d="M 1207 500 L 1207 535" fill="none" stroke="#10b981" stroke-width="1.8" stroke-dasharray="4,4" marker-end="url(#arrow-green)"/>
  </svg>

  <!-- 4 Columns -->
  <div class="diagram-container">

    <!-- COL 1: INGESTION & HOST -->
    <div class="cluster-col">
      <div class="cluster-heading">1. Client &amp; MCP Host</div>

      <div class="card w-col1" style="height: 150px; margin-top: 12px;">
        <span class="mcp-pill pill-blue">NEXT.JS 14 · STREAMLIT</span>
        <div class="card-title">Clinician UI &amp; API</div>
        <div class="card-desc">FastAPI REST gateway<br/>Streamlit workstation<br/>Free-text intake &amp; vitals</div>
      </div>

      <div style="flex: 1;"></div>

      <div class="card w-col1" style="height: 175px; margin-bottom: 18px;">
        <span class="mcp-pill pill-blue">HOST ORCHESTRATOR</span>
        <div class="card-title">LangGraph +<br/>TriageMCPClient</div>
        <div class="card-desc">local | stdio backend parity<br/>Circuit breakers &amp; retries<br/>W3C traceparent context</div>
      </div>
    </div>

    <!-- COL 2: MCP CONTEXT & LLM -->
    <div class="cluster-col">
      <div class="cluster-heading">2. Context MCP &amp; LLM</div>

      <div class="card accent-purple w-col2" style="height: 185px; margin-top: 25px;">
        <span class="mcp-pill pill-purple">MCP SERVER · triage-context</span>
        <div class="card-title">External Context Enrichment</div>
        <div class="card-desc">
          Infermedica v3 parsing (optional)<br/>
          Follow-up question bank<br/>
          Pinecone / Local 384d memory<br/>
          <b>Scoped secrets · graceful degrade</b>
        </div>
      </div>

      <div style="height: 60px;"></div>

      <div class="card w-col2" style="height: 135px; margin-bottom: 18px;">
        <span class="mcp-pill pill-blue">GROQ · LLAMA-3.3-70B</span>
        <div class="card-title">LLM Reasoning Node</div>
        <div class="card-desc">Structured clinical assessment<br/>Reads wrapped untrusted data<br/>Cannot skip or alter safety floor</div>
      </div>
    </div>

    <!-- COL 3: MCP RULES & CONSENSUS -->
    <div class="cluster-col">
      <div class="cluster-heading">3. Safety MCP &amp; Consensus</div>

      <div class="card accent-red w-col3" style="height: 180px; margin-top: 15px;">
        <span class="mcp-pill pill-red">MCP SERVER · triage-rules</span>
        <div class="card-title">Deterministic Safety Floor</div>
        <div class="card-desc">
          Word-boundary red flags &amp; exclusions<br/>
          Clause-scoped NegEx (no LLM negatives)<br/>
          Age-stratified vitals (infant–adult)<br/>
          <b>Resource: rules://ruleset/{ver}</b>
        </div>
      </div>

      <div style="height: 65px;"></div>

      <div class="card accent-red w-col3" style="height: 155px; margin-bottom: 18px;">
        <span class="mcp-pill pill-red">HOST-ENFORCED INVARIANT</span>
        <div class="card-title">Escalate-Never-Downgrade</div>
        <div class="card-desc">
          <b>Final ESI = min(Rules, LLM)</b><br/>
          LLM can escalate, never downgrade<br/>
          °F/°C &amp; BP-prefixed regex guard<br/>
          Verified by Hypothesis property test
        </div>
      </div>
    </div>

    <!-- COL 4: GOVERNANCE & HANDOFF MCP -->
    <div class="cluster-col">
      <div class="cluster-heading">4. Governance &amp; Handoff MCP</div>

      <div class="card w-col4" style="height: 108px; margin-top: 12px;">
        <span class="mcp-pill pill-green">HUMAN-IN-THE-LOOP</span>
        <div class="card-title">Clinician Review Gate</div>
        <div class="card-desc">Mandatory sign-off (ESI 1–2)<br/>Override requires rationale</div>
      </div>

      <div style="height: 36px;"></div>

      <div class="card accent-green w-col4" style="height: 175px;">
        <span class="mcp-pill pill-green">MCP SERVER · triage-handoff</span>
        <div class="card-title">SBAR, FHIR R4 &amp; Audit</div>
        <div class="card-desc">
          Physician SBAR handoff report<br/>
          HL7 FHIR R4 Bundle (base64 DocRef)<br/>
          Idempotent SHA-256 hash-chained log<br/>
          <b>Resource: fhir://templates/sbar-v1</b>
        </div>
      </div>

      <div style="height: 22px;"></div>

      <div class="cluster-heading" style="font-size: 11px; margin-bottom: 5px; height: auto;">Live Triage Output</div>
      <div class="ui-mockup-frame">
        <div class="mockup-top">
          <div style="display:flex; gap:4px;">
            <div style="width:6px; height:6px; border-radius:50%; background:#ef4444;"></div>
            <div style="width:6px; height:6px; border-radius:50%; background:#f59e0b;"></div>
            <div style="width:6px; height:6px; border-radius:50%; background:#10b981;"></div>
          </div>
          <span style="font-size:8px; font-weight:700; color:#64748b; font-family:'JetBrains Mono';">PT-1042 · CHAIN INTACT</span>
        </div>
        <div class="mockup-kpis">
          <div class="mockup-badge">ESI 2</div>
          <div class="mockup-vitals" style="flex:1;">
            HR: 108 | SpO2: 94%<br/>
            BP: 165/95 | Temp: 38.5°C
          </div>
        </div>
        <div style="font-size:8px; color:#cbd5e1; font-family:'JetBrains Mono'; line-height:1.35; background:rgba(255,255,255,0.03); padding:4px 6px; border-radius:4px;">
          • Rules floor: EMERGENCY (0.90ms local)<br/>
          • Audit: SHA-256 verified · FHIR R4 ready
        </div>
      </div>
    </div>

  </div>

  <div class="footer-bar">
    <span>127 PyTest &amp; Hypothesis tests</span>
    <span>•</span>
    <span>local p50: 0.90 ms vs cold stdio: 7.11 s</span>
    <span>•</span>
    <span>10 MCP tools (~2,166 schema tokens)</span>
    <span>•</span>
    <span>Per-server secret isolation</span>
  </div>

</body>
</html>
"""

HTML_PATH = ASSETS / "template_diagram.html"
HTML_PATH.write_text(html_content, encoding="utf-8")


def render() -> None:
    for name in ["system_architecture.png", "architecture_diagram.png"]:
        out = ASSETS / name
        cmd = [
            CHROME,
            "--headless",
            "--disable-gpu",
            "--no-sandbox",
            "--hide-scrollbars",
            "--window-size=1380,780",
            "--force-device-scale-factor=2",
            f"--screenshot={out}",
            str(HTML_PATH),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode == 0 and out.exists():
            print(f"[OK] Rendered {name}: {out.stat().st_size} bytes")
        else:
            print(f"[ERR] Failed {name}: {res.stderr}")


if __name__ == "__main__":
    render()
