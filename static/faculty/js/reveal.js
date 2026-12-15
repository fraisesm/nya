{
  const groups = document.querySelectorAll("[data-reveal-children]");
  if (groups.length && "IntersectionObserver" in window) {
    const observer = new IntersectionObserver((entries) => {
      for (const entry of entries) {
        if (!entry.isIntersecting) continue;
        entry.target.classList.add("is-revealed");
        observer.unobserve(entry.target);
      }
    }, { rootMargin: "0px 0px -16px", threshold: 0.15 });

    for (const group of groups) {
      for (const item of group.children) observer.observe(item);
    }
  }
}
