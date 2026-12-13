const toolSelect = document.querySelector("#tool-select");
const argumentInput = document.querySelector("#argument-input");
const argumentLabel = document.querySelector("#argument-label");
const requestPreview = document.querySelector("#request-preview");
const copyStatus = document.querySelector(".copy-status");
const menuToggle = document.querySelector(".menu-toggle");
const mainNav = document.querySelector("#main-nav");

const toolArguments = {
  tavily_search: {
    label: "2. Search query",
    placeholder: "e.g. latest MCP server updates",
    value: "latest MCP server updates",
  },
  web_scraping_tool: {
    label: "2. Product page URL",
    placeholder: "https://example.com/products/example",
    value: "https://example.com/products/example",
  },
  web_scraping_products_tool: {
    label: "2. Category or listing URL",
    placeholder: "https://example.com/categories/example",
    value: "https://example.com/categories/example",
  },
};

function updateRequestPreview() {
  const toolName = toolSelect.value;
  const argumentValue = argumentInput.value.trim();
  const args =
    toolName === "tavily_search"
      ? { query: argumentValue, max_results: 5 }
      : { page_url: argumentValue };
  requestPreview.textContent = JSON.stringify(
    {
      jsonrpc: "2.0",
      id: 1,
      method: "tools/call",
      params: { name: toolName, arguments: args },
    },
    null,
    2,
  );
}

toolSelect.addEventListener("change", () => {
  const config = toolArguments[toolSelect.value];
  argumentLabel.textContent = config.label;
  argumentInput.placeholder = config.placeholder;
  argumentInput.value = config.value;
  updateRequestPreview();
});

argumentInput.addEventListener("input", updateRequestPreview);

document.querySelectorAll("[data-select-tool]").forEach((card) => {
  card.addEventListener("click", () => {
    toolSelect.value = card.dataset.selectTool;
    toolSelect.dispatchEvent(new Event("change"));
    document.querySelector("#playground").scrollIntoView({ behavior: "smooth" });
    argumentInput.focus({ preventScroll: true });
  });
});

async function copyText(value, statusElement) {
  try {
    await navigator.clipboard.writeText(value);
    statusElement.textContent = "Copied to clipboard.";
  } catch {
    statusElement.textContent = "Copy failed. Select and copy the text manually.";
  }
}

document.querySelectorAll("[data-copy-target]").forEach((button) => {
  button.addEventListener("click", () => {
    const target = document.querySelector(`#${button.dataset.copyTarget}`);
    copyText(target.textContent, copyStatus);
  });
});

document.querySelectorAll("[data-copy-value]").forEach((button) => {
  button.addEventListener("click", () => {
    const status = document.querySelector(".connection-status");
    copyText(button.dataset.copyValue, status);
  });
});

menuToggle.addEventListener("click", () => {
  const isExpanded = menuToggle.getAttribute("aria-expanded") === "true";
  menuToggle.setAttribute("aria-expanded", String(!isExpanded));
  mainNav.classList.toggle("is-open", !isExpanded);
});

mainNav.querySelectorAll("a").forEach((link) => {
  link.addEventListener("click", () => {
    menuToggle.setAttribute("aria-expanded", "false");
    mainNav.classList.remove("is-open");
  });
});
