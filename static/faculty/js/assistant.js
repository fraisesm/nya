{
  const panel = document.querySelector(".assistant-panel");
  if (panel) {
    const launch = document.querySelector(".assistant-launch");
    const close = panel.querySelector(".assistant-close");
    const form = panel.querySelector(".assistant-form");
    const input = form.elements.question;
    const submit = form.querySelector('button[type="submit"]');
    const thread = panel.querySelector(".assistant-thread");
    const history = panel.querySelector(".assistant-history");
    const examples = panel.querySelector(".assistant-examples");
    const viewport = window.visualViewport;
    let topic = "";
    let misses = 0;

    function syncViewport() {
      if (!viewport || panel.hidden) return;
      const bottom = Math.max(0, document.documentElement.clientHeight - viewport.height - viewport.offsetTop);
      const followLatest = thread.scrollHeight - thread.clientHeight - thread.scrollTop < 24;
      panel.style.setProperty("--assistant-viewport-height", `${viewport.height}px`);
      panel.style.setProperty("--assistant-viewport-bottom", `${bottom}px`);
      if (followLatest && examples.hidden) thread.scrollTop = thread.scrollHeight;
    }

    function setOpen(open) {
      panel.hidden = !open;
      launch.setAttribute("aria-expanded", String(open));
      if (open) syncViewport();
      (open ? close : launch).focus({ preventScroll: true });
    }

    function addMessage(text, visitor = false) {
      const message = document.createElement("div");
      message.className = visitor ? "assistant-message assistant-message--visitor" : "assistant-message";
      const body = document.createElement("p");
      body.textContent = text;
      message.append(body);
      history.append(message);
      thread.scrollTop = thread.scrollHeight;
      return message;
    }

    launch.hidden = false;
    viewport?.addEventListener("resize", syncViewport);
    viewport?.addEventListener("scroll", syncViewport);
    launch.addEventListener("click", () => setOpen(panel.hidden));
    close.addEventListener("click", () => setOpen(false));
    panel.addEventListener("keydown", (event) => {
      if (event.key === "Escape") {
        event.preventDefault();
        setOpen(false);
      }
    });

    function ask(question) {
      if (submit.disabled) return;
      input.value = question;
      form.requestSubmit();
    }

    examples.querySelectorAll("[data-assistant-question]").forEach((button) => {
      button.addEventListener("click", () => ask(button.dataset.assistantQuestion));
    });

    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const question = input.value.trim();
      if (submit.disabled || !question) return;

      const fields = new FormData(form);
      fields.set("question", question);
      if (topic) fields.set("topic", topic);
      if (misses) fields.set("misses", String(misses));
      input.value = "";
      submit.disabled = true;
      examples.hidden = true;
      addMessage(question, true);

      try {
        const response = await fetch(form.action, { method: "POST", body: fields });
        const data = await response.json();
        if (!response.ok || typeof data.answer !== "string") throw new Error("Missing answer");
        topic = typeof data.topic === "string" ? data.topic : "";
        misses = Number.isInteger(data.misses) ? data.misses : 0;
        const message = addMessage(data.answer);
        if (data.suggest_joke === true) {
          const actions = document.createElement("div");
          actions.className = "assistant-links";
          const button = document.createElement("button");
          button.type = "button";
          button.className = "pill";
          button.textContent = "Рассказать шутку";
          button.addEventListener("click", () => ask("Расскажи шутку"));
          actions.append(button);
          message.append(actions);
        }
        const sources = data.sources || [];
        const sourceUrls = new Set(sources.map(source => source.href));
        const links = buildLinks((data.links || []).filter(link => !sourceUrls.has(link.href)));
        if (links.childElementCount) message.append(links);
        if (sources.length) {
          const details = document.createElement("details");
          details.className = "assistant-sources";
          details.open = true;
          const label = document.createElement("summary");
          label.textContent = "Источники";
          details.append(label, buildLinks(sources));
          message.append(details);
        }
        thread.scrollTop = thread.scrollHeight;
      } catch {
        addMessage("Не удалось получить ответ. Попробуй ещё раз.");
        if (!input.value) input.value = question;
      } finally {
        submit.disabled = false;
      }
    });

    function buildLinks(items) {
      const links = document.createElement("ul");
      links.className = "assistant-links";
      for (const link of items) {
        let target;
        try {
          target = new URL(link.href, location.origin);
        } catch {
          continue;
        }
        if (!["http:", "https:", "mailto:", "tel:"].includes(target.protocol)) continue;
        const item = document.createElement("li");
        const anchor = document.createElement("a");
        anchor.className = "section-link";
        anchor.href = target.href;
        anchor.textContent = link.label;
        item.append(anchor);
        links.append(item);
      }
      return links;
    }
  }
}
