{
  const header = document.querySelector(".site-header");
  const menuToggle = header.querySelector(".menu-toggle");
  const searchToggle = header.querySelector(".search-toggle");
  const nav = document.getElementById("site-navigation");
  const searchInput = document.getElementById("header-query");
  const submenuToggles = nav.querySelectorAll(".subnav-toggle");
  const wideMenu = window.matchMedia("(min-width: 1024px)");
  const wideSearch = window.matchMedia("(min-width: 768px)");
  let openSubmenu = null;

  function isExpanded(button) {
    return button.getAttribute("aria-expanded") === "true";
  }

  function setExpanded(button, open) {
    button.setAttribute("aria-expanded", String(open));
  }

  function closeSubmenu(restoreFocus = false) {
    if (!openSubmenu) return;
    const button = openSubmenu;
    openSubmenu = null;
    document.getElementById(button.getAttribute("aria-controls")).hidden = true;
    setExpanded(button, false);
    if (restoreFocus) button.focus();
  }

  function setMenu(open) {
    setExpanded(menuToggle, open);
    menuToggle.setAttribute("aria-label", open ? "Закрыть меню" : "Открыть меню");
    header.classList.toggle("site-header--menu-open", open);
    if (!open) closeSubmenu();
  }

  function setSearch(open) {
    setExpanded(searchToggle, open);
    searchToggle.setAttribute("aria-label", open ? "Закрыть поиск" : "Открыть поиск");
    header.classList.toggle("site-header--search-open", open);
  }

  for (const button of submenuToggles) {
    const submenu = document.getElementById(button.getAttribute("aria-controls"));
    submenu.hidden = true;
    button.hidden = false;
    button.addEventListener("click", () => {
      const shouldOpen = !isExpanded(button);
      closeSubmenu();
      if (!shouldOpen) return;
      openSubmenu = button;
      setExpanded(button, true);
      submenu.hidden = false;
    });
  }

  menuToggle.hidden = false;
  searchToggle.hidden = false;
  header.classList.add("site-header--enhanced");

  menuToggle.addEventListener("click", () => {
    setSearch(false);
    setMenu(!isExpanded(menuToggle));
  });

  searchToggle.addEventListener("click", () => {
    const shouldOpen = !isExpanded(searchToggle);
    setMenu(false);
    setSearch(shouldOpen);
    if (shouldOpen) searchInput.focus();
  });

  nav.addEventListener("click", (event) => {
    if (!event.target.closest("a")) return;
    if (isExpanded(menuToggle)) setMenu(false);
    else closeSubmenu();
  });

  document.addEventListener("click", (event) => {
    if (openSubmenu && !openSubmenu.parentElement.contains(event.target)) closeSubmenu();
    if (header.contains(event.target)) return;
    if (isExpanded(menuToggle)) setMenu(false);
    if (isExpanded(searchToggle)) setSearch(false);
  });

  document.addEventListener("focusin", (event) => {
    if (openSubmenu && !openSubmenu.parentElement.contains(event.target)) closeSubmenu();
  });

  document.addEventListener("keydown", (event) => {
    if (event.key !== "Escape") return;
    if (openSubmenu) {
      event.preventDefault();
      const focusInMenu = openSubmenu.parentElement.contains(document.activeElement);
      closeSubmenu(focusInMenu);
    } else if (isExpanded(searchToggle)) {
      event.preventDefault();
      setSearch(false);
      searchToggle.focus();
    } else if (isExpanded(menuToggle)) {
      event.preventDefault();
      setMenu(false);
      menuToggle.focus();
    }
  });

  wideMenu.addEventListener("change", () => {
    const focusInNav = nav.contains(document.activeElement);
    setMenu(false);
    if (!wideMenu.matches && focusInNav) menuToggle.focus();
    if (wideMenu.matches && document.activeElement === menuToggle) {
      nav.querySelector(".header-nav-link").focus();
    }
  });

  wideSearch.addEventListener("change", () => {
    const focusInSearch = header.querySelector(".header-search").contains(document.activeElement);
    setSearch(false);
    if (!wideSearch.matches && focusInSearch) searchToggle.focus();
    if (wideSearch.matches && document.activeElement === searchToggle) searchInput.focus();
  });
}
