"""Public HTML introduction page for the MCP server."""

INTRODUCTION_HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description" content="Connect shoaib-mcp web search and product research tools to your MCP client.">
  <title>shoaib-mcp — One MCP server. Every agent.</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=DM+Mono:wght@400;500&family=Manrope:wght@400;500;600;700;800&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="/intro.css">
</head>
<body>
  <header class="site-header">
    <div class="nav-wrap">
      <a class="brand" href="/" aria-label="shoaib-mcp home">
        <span class="brand-mark" aria-hidden="true">⌘</span>
        <span>shoaib-mcp</span>
        <span class="version-pill">v1.0 <i></i> Stateless</span>
      </a>
      <button class="menu-toggle" type="button" aria-expanded="false" aria-controls="main-nav">Menu</button>
      <nav class="main-nav" id="main-nav" aria-label="Main navigation">
        <a href="#architecture">Architecture</a>
        <a href="#comparison">Why MCP</a>
        <a href="#tools">Tools</a>
        <a href="#playground">Playground</a>
        <a href="#quickstart">Quickstart</a>
      </nav>
      <div class="nav-actions">
        <a class="repo-link" href="https://github.com/AhmedSho3ib/shoaib-mcp">GitHub <span aria-hidden="true">↗</span></a>
        <a class="button button-small button-primary" href="#quickstart">Connect client <span aria-hidden="true">→</span></a>
      </div>
    </div>
  </header>

  <main>
    <section class="hero section-wrap">
      <div class="hero-copy">
        <div class="eyebrow"><span class="pulse-dot"></span> JSON-RPC 2.0 <b>·</b> Streamable HTTP <b>·</b> Server-side provider keys</div>
        <h1>One MCP server.<br><span>Every AI agent.</span></h1>
        <p class="hero-lead">Bring web search and product research to your MCP-compatible clients through one secure endpoint. Connect once; keep provider credentials on the server.</p>
        <div class="hero-actions">
          <a class="button button-primary" href="#quickstart">Get connection details <span aria-hidden="true">→</span></a>
          <a class="button button-secondary" href="#playground">Explore tool calls <span aria-hidden="true">⌄</span></a>
        </div>
        <div class="env-chip"><span>.env</span><code>MCP_SERVER_URL=https://shoaib-mcp.vercel.app/mcp</code></div>
      </div>
      <div class="hero-visual">
        <div class="visual-glow"></div>
        <div class="visual-card">
          <div class="visual-top"><span><i></i> MCP CONNECTION</span><span class="live-pill">STATELESS</span></div>
          <div class="visual-flow">
            <div class="flow-node client-node"><span class="node-icon">✳</span><strong>AI client</strong><small>Claude · Cursor · Agents</small></div>
            <div class="flow-connector"><span></span><small>Streamable HTTP</small><span></span></div>
            <div class="flow-node server-node"><span class="server-symbol">⌘</span><strong>shoaib-mcp</strong><small>Bearer token · /mcp</small></div>
            <div class="flow-connector"><span></span><small>server-side keys</small><span></span></div>
            <div class="flow-tools"><span>⌕ <b>Web search</b></span><span>▤ <b>Page extraction</b></span><span>◇ <b>Product listings</b></span></div>
          </div>
          <div class="visual-foot"><span>ONE ENDPOINT</span><span>THREE TOOLS</span><span>YOUR PROVIDER KEYS STAY PRIVATE</span></div>
        </div>
      </div>
    </section>

    <section class="section-wrap architecture-section" id="architecture">
      <div class="section-heading">
        <div><div class="eyebrow">01 / Architecture</div><h2>One connection. A clear path to your tools.</h2></div>
        <p>Compatible MCP clients connect to the server over Streamable HTTP. Provider API keys are configured by the server operator.</p>
      </div>
      <figure class="topology">
        <div class="topology-grid" aria-label="Interactive MCP connection topology">
          <div class="topology-group">
            <div class="topology-group-label">MCP CLIENT</div>
            <button class="topology-node topology-client" type="button" data-topology-node="client" aria-pressed="false">
              <span class="topology-icon" aria-hidden="true">✳</span>
              <span><strong>AI client</strong><small>Claude · Cursor · MCP apps</small></span>
            </button>
          </div>
          <div class="topology-link is-active" data-topology-link="client-server" aria-hidden="true">
            <span>Streamable HTTP</span><i></i>
          </div>
          <button class="topology-node topology-server is-selected" type="button" data-topology-node="server" aria-pressed="true">
            <span class="topology-server-status"><i></i> MCP SERVER</span>
            <span class="topology-server-mark" aria-hidden="true">⌘</span>
            <strong>shoaib-mcp</strong>
            <code>https://shoaib-mcp.vercel.app/mcp</code>
            <small>Bearer key authentication</small>
          </button>
          <div class="topology-link is-active" data-topology-link="server-tools" aria-hidden="true">
            <span>Tool calls</span><i></i>
          </div>
          <div class="topology-group">
            <div class="topology-group-label">AVAILABLE TOOLS</div>
            <div class="topology-tools">
              <button class="topology-node topology-tool" type="button" data-topology-node="search" aria-pressed="false">
                <span class="topology-tool-icon" aria-hidden="true">⌕</span>
                <span><strong>tavily_search</strong><small>Web search</small></span>
              </button>
              <button class="topology-node topology-tool" type="button" data-topology-node="product" aria-pressed="false">
                <span class="topology-tool-icon" aria-hidden="true">▤</span>
                <span><strong>web_scraping_tool</strong><small>Product page extraction</small></span>
              </button>
              <button class="topology-node topology-tool" type="button" data-topology-node="listing" aria-pressed="false">
                <span class="topology-tool-icon" aria-hidden="true">◇</span>
                <span><strong>web_scraping_products_tool</strong><small>Product listing extraction</small></span>
              </button>
            </div>
          </div>
        </div>
        <div class="topology-detail" aria-live="polite">
          <span>SELECTED NODE</span>
          <p id="topology-description">The server exposes the /mcp endpoint and validates client bearer keys. Provider keys stay on the server.</p>
        </div>
        <figcaption>Illustrative request path · Select a node to see its role</figcaption>
      </figure>
    </section>

    <section class="section-wrap comparison-section" id="comparison">
      <div class="section-heading centered-heading">
        <div class="eyebrow">02 / Why centralize?</div>
        <h2>Stop spreading provider setup across projects.</h2>
        <p>Keep client configuration focused on one MCP connection while the server manages its own provider integrations.</p>
      </div>
      <div class="comparison-grid">
        <article class="compare-card before-card">
          <div class="card-kicker"><span class="status-x">×</span> BEFORE <span class="card-metric">REPEATED SETUP</span></div>
          <h3>Provider details in every project</h3>
          <ul>
            <li>Each project needs its own search and scraping wrappers.</li>
            <li>Provider keys have to be distributed to every client environment.</li>
            <li>Custom tools need separate integration work for each agent.</li>
          </ul>
          <pre><code>TAVILY_API_KEY=...
SCRAPEGRAPH_API_KEY=...
# repeated per project</code></pre>
        </article>
        <article class="compare-card after-card">
          <div class="card-kicker"><span class="status-check">✓</span> WITH SHOAIB-MCP <span class="card-metric">ONE ENDPOINT</span></div>
          <h3>One MCP connection for these tools</h3>
          <ul>
            <li>Clients authenticate to the MCP endpoint with a bearer key.</li>
            <li>Provider API keys stay configured on the server.</li>
            <li>Use the same tool set from any compatible client.</li>
          </ul>
          <pre><code>MCP_SERVER_URL=https://shoaib-mcp.vercel.app/mcp
MCP_API_KEY=your_access_key</code></pre>
        </article>
      </div>
      <p class="security-note">Your MCP access key is still sensitive. Store it in your client’s secret settings; never paste it into public code or a URL.</p>
    </section>

    <section class="section-wrap tools-section" id="tools">
      <div class="section-heading">
        <div><div class="eyebrow">03 / Available tools</div><h2>Three tools. Ready for your client.</h2></div>
        <span class="count-pill"><i></i> 3 registered tools</span>
      </div>
      <div class="tool-grid">
        <button class="tool-card" type="button" data-select-tool="tavily_search">
          <span class="tool-type">SEARCH</span><span class="tool-name">tavily_search</span>
          <p>Search the web and return relevant results.</p>
          <span class="parameter"><code>query</code> string <b>required</b></span>
          <span class="parameter"><code>max_results</code> integer <b>default 5 · 1–10</b></span>
          <span class="tool-action">Build a sample call <span>→</span></span>
        </button>
        <button class="tool-card" type="button" data-select-tool="web_scraping_tool">
          <span class="tool-type extraction-type">PRODUCT PAGE</span><span class="tool-name">web_scraping_tool</span>
          <p>Extract factual product details from a single product page.</p>
          <span class="parameter"><code>page_url</code> string <b>required</b></span>
          <span class="tool-action">Build a sample call <span>→</span></span>
        </button>
        <button class="tool-card" type="button" data-select-tool="web_scraping_products_tool">
          <span class="tool-type commerce-type">LISTING PAGE</span><span class="tool-name">web_scraping_products_tool</span>
          <p>Extract product details from a category or listing page.</p>
          <span class="parameter"><code>page_url</code> string <b>required</b></span>
          <span class="tool-action">Build a sample call <span>→</span></span>
        </button>
      </div>
      <p class="section-footnote">Extraction is limited to public HTTP(S) pages. Provider credentials and billing are managed by the server operator.</p>
    </section>

    <section class="section-wrap playground-section" id="playground">
      <div class="section-heading">
        <div><div class="eyebrow">04 / Request builder</div><h2>Preview an MCP tool call.</h2></div>
        <span class="preview-pill"><i></i> PREVIEW ONLY · NO REQUEST SENT</span>
      </div>
      <div class="playground-panel">
        <div class="builder-pane">
          <label for="tool-select">1. Choose a tool</label>
          <select id="tool-select">
            <option value="tavily_search">tavily_search</option>
            <option value="web_scraping_tool">web_scraping_tool</option>
            <option value="web_scraping_products_tool">web_scraping_products_tool</option>
          </select>
          <label id="argument-label" for="argument-input">2. Search query</label>
          <input id="argument-input" type="text" value="latest MCP server updates" autocomplete="off">
          <div class="request-headers">
            <span class="code-caption">// Request</span>
            <code>POST /mcp</code>
            <code>Authorization: Bearer YOUR_MCP_API_KEY</code>
            <code>Accept: application/json, text/event-stream</code>
          </div>
          <button class="button button-primary copy-button" type="button" data-copy-target="request-preview">Copy JSON-RPC request</button>
          <p class="copy-status" aria-live="polite"></p>
        </div>
        <div class="preview-pane">
          <div class="preview-title"><span>JSON-RPC 2.0</span><span>tools/call</span></div>
          <pre><code id="request-preview">{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "tools/call",
  "params": {
    "name": "tavily_search",
    "arguments": {
      "query": "latest MCP server updates",
      "max_results": 5
    }
  }
}</code></pre>
          <p class="preview-note">Initialize the MCP connection first. This preview does not execute calls or handle your access key.</p>
        </div>
      </div>
    </section>

    <section class="section-wrap quickstart-section" id="quickstart">
      <div class="quickstart-card">
        <div class="quickstart-copy">
          <div class="eyebrow">05 / Plug and play</div>
          <h2>Connect your client.</h2>
          <p>Choose Streamable HTTP, then enter the endpoint and bearer header in your MCP client. Ask the server owner for an access key.</p>
          <ol>
            <li>Set the MCP server URL.</li>
            <li>Add <code>Authorization: Bearer YOUR_MCP_API_KEY</code>.</li>
            <li>Initialize, then discover and call tools.</li>
          </ol>
          <a class="text-link" href="https://github.com/AhmedSho3ib/shoaib-mcp/blob/main/postman/shoaib-mcp.postman_collection.json">Import the Postman collection <span>↗</span></a>
        </div>
        <div class="connection-card">
          <div class="connection-card-head"><span>CONNECTION DETAILS</span><span class="live-pill">STREAMABLE HTTP</span></div>
          <div class="connection-field"><span>Server URL</span><code>https://shoaib-mcp.vercel.app/mcp</code><button type="button" class="copy-value" data-copy-value="https://shoaib-mcp.vercel.app/mcp" aria-label="Copy MCP server URL">Copy</button></div>
          <div class="connection-field"><span>Authorization header</span><code>Bearer YOUR_MCP_API_KEY</code><button type="button" class="copy-value" data-copy-value="Authorization: Bearer YOUR_MCP_API_KEY" aria-label="Copy authorization header">Copy</button></div>
          <p class="connection-warning">Replace the placeholder with your own key. Do not share it publicly.</p>
          <div class="connection-card-foot"><span>Endpoint status</span><a href="/health"><i></i> Health check <span>↗</span></a></div>
          <p class="copy-status connection-status" aria-live="polite"></p>
        </div>
      </div>
    </section>
  </main>

  <footer class="site-footer">
    <div class="footer-inner">
      <a class="brand footer-brand" href="/"><span class="brand-mark" aria-hidden="true">⌘</span><span>shoaib-mcp</span></a>
      <span>FastAPI <b>·</b> MCP Streamable HTTP <b>·</b> Server-side provider integrations</span>
      <a href="https://github.com/AhmedSho3ib/shoaib-mcp">AhmedSho3ib/shoaib-mcp <span>↗</span></a>
    </div>
  </footer>
  <script src="/intro.js" defer></script>
</body>
</html>"""
