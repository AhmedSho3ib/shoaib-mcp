"""Public HTML introduction page for the MCP server."""

INTRODUCTION_HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description" content="Connect to shoaib-mcp, a web search and product research MCP server.">
  <title>shoaib-mcp — Connect your MCP client</title>
  <style>
    :root { color-scheme: dark; font-family: Inter, ui-sans-serif, system-ui, sans-serif; background: #0b1020; color: #eef2ff; }
    * { box-sizing: border-box; }
    body { margin: 0; min-height: 100vh; background: radial-gradient(ellipse at 15% 0%, #172554 0, transparent 42%), #0b1020; }
    main { width: min(880px, calc(100% - 32px)); margin: 0 auto; padding: 72px 0 56px; }
    .eyebrow { color: #93c5fd; font-size: .82rem; font-weight: 700; letter-spacing: .12em; text-transform: uppercase; }
    h1 { margin: 14px 0; font-size: clamp(2.4rem, 8vw, 4.5rem); letter-spacing: -.055em; line-height: 1.04; }
    h1 span { color: #60a5fa; }
    .lead { max-width: 650px; color: #bac5dc; font-size: 1.15rem; line-height: 1.7; }
    .intro-image { display: block; width: 100%; height: auto; margin: 34px 0; border: 1px solid #293653; border-radius: 18px; box-shadow: 0 24px 80px rgb(0 0 0 / 35%); }
    section { margin-top: 32px; padding: 24px; border: 1px solid #293653; border-radius: 18px; background: rgb(16 24 43 / 88%); }
    h2 { margin: 0 0 16px; font-size: 1.2rem; }
    p, li { color: #bac5dc; line-height: 1.65; }
    code, pre { font-family: ui-monospace, SFMono-Regular, Consolas, monospace; }
    code { color: #bfdbfe; overflow-wrap: anywhere; }
    pre { overflow-x: auto; margin: 12px 0 0; padding: 18px; border-radius: 12px; background: #080d18; color: #dbeafe; font-size: .9rem; line-height: 1.6; }
    .tools { display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 12px; }
    .tool { padding: 16px; border: 1px solid #293653; border-radius: 12px; }
    .tool code { font-size: .88rem; }
    .tool p { margin: 8px 0 0; font-size: .94rem; }
    a { color: #93c5fd; }
    .note { border-left: 3px solid #60a5fa; padding-left: 14px; }
    footer { margin-top: 28px; color: #8794ad; font-size: .9rem; }
    @media (max-width: 520px) { main { padding-top: 44px; } section { padding: 19px; } }
  </style>
</head>
<body>
  <main>
    <div class="eyebrow">Model Context Protocol · Streamable HTTP</div>
    <h1>Meet <span>shoaib-mcp</span></h1>
    <p class="lead">Give your MCP-compatible assistant web search and product research tools through one secure server.</p>
    <img class="intro-image" src="/intro-image.jpeg" alt="Diagram showing shoaib-mcp connecting MCP clients to web search and product research tools.">

    <section aria-labelledby="connect-title">
      <h2 id="connect-title">Connect your MCP client</h2>
      <p>Choose <strong>Streamable HTTP</strong> as the transport and use these connection details:</p>
      <ul>
        <li>Server URL: <code>https://shoaib-mcp.vercel.app/mcp</code></li>
        <li>Header: <code>Authorization: Bearer YOUR_MCP_API_KEY</code></li>
      </ul>
      <p class="note">Access requires an API key from the server owner. Keep it private; never publish it or include it in a URL.</p>
      <p>For Postman, import the <a href="https://github.com/AhmedSho3ib/shoaib-mcp/blob/main/postman/shoaib-mcp.postman_collection.json">shoaib-mcp collection</a>, set its <code>mcpApiKey</code> variable, then initialize the connection.</p>
    </section>

    <section aria-labelledby="tools-title">
      <h2 id="tools-title">Available tools</h2>
      <div class="tools">
        <article class="tool"><code>tavily_search</code><p>Search the web and return relevant results.</p></article>
        <article class="tool"><code>web_scraping_tool</code><p>Extract factual product details from a product page.</p></article>
        <article class="tool"><code>web_scraping_products_tool</code><p>Extract products from a category or listing page.</p></article>
      </div>
      <p>Search and extraction are powered by provider accounts configured by the server operator.</p>
    </section>

    <footer>
      Health check: <a href="/health"><code>/health</code></a> · MCP endpoint: <code>/mcp</code> ·
      <a href="https://github.com/AhmedSho3ib/shoaib-mcp">GitHub repository</a>
    </footer>
  </main>
</body>
</html>"""
