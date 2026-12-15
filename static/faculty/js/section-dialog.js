{
  const dialog = document.querySelector(".section-dialog");
  if (typeof dialog.showModal === "function") {
    const title = dialog.querySelector("#dialog-title");
    const content = dialog.querySelector(".dialog-content");
    const pageLink = dialog.querySelector(".dialog-page-link");
    let controller;
    let returnFocus;

    for (const link of document.querySelectorAll("[data-section-dialog]")) {
      link.setAttribute("aria-haspopup", "dialog");
    }

    document.addEventListener("click", async (event) => {
      const link = event.target.closest("a[data-section-dialog]");
      if (!link || event.defaultPrevented || event.button !== 0 ||
          event.ctrlKey || event.metaKey || event.shiftKey || event.altKey || dialog.open) return;

      event.preventDefault();
      const destination = new URL(link.href);
      const sectionId = decodeURIComponent(destination.hash.slice(1));
      const fromSubmenu = link.closest(".header-nav-group");
      returnFocus = fromSubmenu
        ? fromSubmenu.querySelector(".subnav-toggle")
        : link;
      if (fromSubmenu && !returnFocus.getClientRects().length) {
        returnFocus = document.querySelector(".menu-toggle");
      }

      controller = new AbortController();
      const { signal } = controller;
      title.textContent = (link.querySelector("strong") || link).textContent.trim();
      pageLink.href = destination.href;
      content.textContent = "Загружаем раздел…";
      dialog.showModal();

      try {
        let source = document;
        if (destination.pathname !== location.pathname || destination.search !== location.search) {
          const response = await fetch(destination, { signal });
          if (!response.ok) throw new Error("Section request failed");
          source = new DOMParser().parseFromString(await response.text(), "text/html");
        }
        if (signal.aborted) return;

        const section = source.getElementById(sectionId)?.closest("section");
        if (!section) throw new Error("Section not found");
        const copy = section.cloneNode(true);
        const heading = copy.querySelector("h2");
        title.textContent = heading?.textContent.trim() || title.textContent;
        heading?.remove();
        for (const element of copy.querySelectorAll("[id]")) element.removeAttribute("id");
        for (const anchor of copy.querySelectorAll("a[href]")) {
          anchor.href = new URL(anchor.getAttribute("href"), destination);
        }
        content.replaceChildren(...copy.childNodes);
      } catch {
        if (!signal.aborted) content.textContent = "Не удалось загрузить раздел. Его можно открыть на странице.";
      }
    });

    pageLink.addEventListener("click", (event) => {
      if (event.defaultPrevented || event.button !== 0 ||
          event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;

      returnFocus = null;
      dialog.close();
    });

    dialog.addEventListener("close", () => {
      controller?.abort();
      returnFocus?.focus();
    });
  }
}
