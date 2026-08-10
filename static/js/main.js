(function initEditor() {
  const editorEl = document.getElementById("editor");
  if (!editorEl || typeof Quill === "undefined") return;

  const quill = new Quill("#editor", {
    theme: "snow",
    modules: {
      toolbar: [
        ["bold", "italic"],
        ["link"],
        [{ header: [2, 3, false] }],
        [{ list: "ordered" }, { list: "bullet" }],
        ["blockquote"],
      ],
    },
  });

  const hidden = document.getElementById("body-hidden");
  const form = document.getElementById("content-form");

  form.addEventListener("submit", () => {
    hidden.value = quill.root.innerHTML;
  });
})();

(function initTagAutocomplete() {
  const input = document.getElementById("tags-input");
  const box = document.getElementById("tag-suggestions");
  if (!input || !box) return;

  let timer = null;

  function currentFragment() {
    const parts = input.value.split(",");
    return parts[parts.length - 1].trim();
  }

  function replaceLastFragment(value) {
    const parts = input.value.split(",");
    parts[parts.length - 1] = " " + value;
    input.value = parts
      .map((p, i) => (i === 0 ? p.trim() : p))
      .join(",")
      .replace(/^,\s*/, "");
    input.value = parts.join(",").replace(/,\s*$/, "");
    input.value =
      input.value
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean)
        .join(", ") + ", ";
    input.focus();
    box.innerHTML = "";
  }

  input.addEventListener("input", () => {
    clearTimeout(timer);
    const fragment = currentFragment();
    if (!fragment) {
      box.innerHTML = "";
      return;
    }
    timer = setTimeout(async () => {
      try {
        const res = await fetch(`/api/tags?q=${encodeURIComponent(fragment)}`);
        const names = await res.json();
        box.innerHTML = "";
        names.forEach((name) => {
          const span = document.createElement("span");
          span.textContent = name;
          span.addEventListener("click", () => replaceLastFragment(name));
          box.appendChild(span);
        });
      } catch (e) {
        box.innerHTML = "";
      }
    }, 200);
  });
})();
