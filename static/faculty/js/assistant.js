{
  const panel = document.querySelector(".assistant-panel");
  if (panel) {
    const launch = document.querySelector(".assistant-launch");
    const close = panel.querySelector(".assistant-close");
    const form = panel.querySelector(".assistant-form");
    const input = form.elements.question;
    const submit = form.querySelector('button[type="submit"]');
    const history = panel.querySelector(".assistant-history");
    const examples = panel.querySelector(".assistant-examples");
    let topic = "";

    function setOpen(open) {
      panel.hidden = !open;
      launch.setAttribute("aria-expanded", String(open));
      (open ? close : launch).focus();
    }

    function addMessage(text, visitor = false) {
      const message = document.createElement("div");
      message.className = visitor ? "assistant-message assistant-message--visitor" : "assistant-message";
      const body = document.createElement("p");
      body.textContent = text;
      message.append(body);
      history.append(message);
      history.scrollTop = history.scrollHeight;
      return message;
    }

    launch.hidden = false;
    launch.addEventListener("click", () => setOpen(panel.hidden));
    close.addEventListener("click", () => setOpen(false));
    panel.addEventListener("keydown", (event) => {
      if (event.key === "Escape") {
        event.preventDefault();
        setOpen(false);
      }
    });

    examples.querySelectorAll("[data-assistant-question]").forEach((button) => {
      button.addEventListener("click", () => {
        input.value = button.dataset.assistantQuestion;
        form.requestSubmit();
      });
    });

    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const question = input.value.trim();
      if (submit.disabled || !question) return;

      const fields = new FormData(form);
      fields.set("question", question);
      if (topic) fields.set("topic", topic);
      input.value = "";
      submit.disabled = true;
      if (!panel.hidden) input.focus({ preventScroll: true });
      examples.hidden = true;
      addMessage(question, true);

      try {
        const response = await fetch(form.action, { method: "POST", body: fields });
        const data = await response.json();
        if (!response.ok || typeof data.answer !== "string") throw new Error("Missing answer");
        topic = typeof data.topic === "string" ? data.topic : "";
        const message = addMessage(data.answer);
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
        history.scrollTop = history.scrollHeight;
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
