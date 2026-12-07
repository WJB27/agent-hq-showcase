export function initDemo(root) {
  if (!root) return;
  const video = root.querySelector("video");
  const button = root.querySelector("[data-play]");
  const poster = root.querySelector("[data-poster]");
  if (!video || !button) return;

  const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  let armed = false;

  function arm() {
    if (armed) return;
    video.querySelectorAll("source").forEach((source) => {
      if (source.dataset.src && !source.getAttribute("src")) source.src = source.dataset.src;
    });
    video.load();
    armed = true;
  }

  function play() {
    arm();
    video.hidden = false;
    video.controls = reduced;
    if (poster) poster.hidden = true;
    button.hidden = true;
    const attempt = video.play();
    if (attempt && typeof attempt.catch === "function") {
      attempt.catch(() => {
        button.hidden = false;
      });
    }
  }

  button.addEventListener("click", play);

  if (reduced || !("IntersectionObserver" in window)) return;
  const observer = new IntersectionObserver((entries) => {
    if (!entries.some((entry) => entry.isIntersecting)) return;
    observer.disconnect();
    play();
  }, { rootMargin: "160px" });
  observer.observe(root);
}
