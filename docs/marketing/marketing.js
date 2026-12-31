(() => {
  const slides = [...document.querySelectorAll(".gallery-slide")];
  const thumbs = [...document.querySelectorAll("[data-gallery-thumb]")];
  const mainImage = document.querySelector("[data-main-image]");
  const toast = document.querySelector("[data-toast]");

  function showSlide(index) {
    const target = slides.find((slide) => slide.dataset.slide === String(index));
    if (!target) return;
    slides.forEach((slide) => slide.classList.toggle("active", slide === target));
    thumbs.forEach((thumb) => {
      const active = thumb.dataset.galleryThumb === String(index);
      thumb.classList.toggle("active", active);
      thumb.setAttribute("aria-pressed", String(active));
    });
    if (mainImage) {
      const image = target.querySelector("img");
      if (image && mainImage.src !== image.src) mainImage.src = image.src;
    }
  }

  thumbs.forEach((thumb) => {
    thumb.addEventListener("click", () => showSlide(thumb.dataset.galleryThumb));
  });

  document.querySelectorAll(".color-swatch").forEach((swatch) => {
    swatch.addEventListener("click", () => {
      document.querySelectorAll(".color-swatch").forEach((item) => {
        item.classList.toggle("active", item === swatch);
        item.setAttribute("aria-pressed", String(item === swatch));
      });
      const colorLabel = document.querySelector("[data-color-label]");
      if (colorLabel) colorLabel.textContent = swatch.dataset.color;
    });
  });

  function showToast(text) {
    if (!toast) return;
    toast.textContent = text;
    toast.classList.add("show");
    window.clearTimeout(showToast.timer);
    showToast.timer = window.setTimeout(() => toast.classList.remove("show"), 3600);
  }

  document.querySelectorAll("[data-demo-action]").forEach((button) => {
    button.addEventListener("click", () => {
      showToast("这是商品详情页概念样机，不会产生订单或收藏。");
    });
  });

  document.querySelectorAll("[data-scroll-top]").forEach((button) => {
    button.addEventListener("click", () => window.scrollTo({ top: 0, behavior: "smooth" }));
  });
})();
