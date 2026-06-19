(() => {
  "use strict";
  const isChinese = /\/zh(?:\/|$)/.test(window.location.pathname);
  const sourceLanguage = isChinese ? "/zh/" : "/en/";
  const targetLanguage = isChinese ? "/en/" : "/zh/";
  const target = window.location.pathname.replace(sourceLanguage, targetLanguage);
  const menu = document.querySelector(".right-buttons");
  if (menu && target !== window.location.pathname) {
    const link = document.createElement("a");
    link.className = "language-link";
    link.href = target;
    link.textContent = isChinese ? "English" : "中文";
    link.title = isChinese ? "Read in English" : "阅读中文版";
    menu.prepend(link);
  }
  const main = document.querySelector("main");
  if (main) {
    const footer = document.createElement("footer");
    footer.className = "book-license";
    footer.innerHTML = isChinese
      ? '正文与图片采用 <a href="https://creativecommons.org/licenses/by/4.0/deed.zh-hans">CC BY 4.0</a>；代码采用 <a href="https://github.com/Inspiration-Overflow/computational-optics/blob/main/LICENSE">MIT License</a>。'
      : 'Text and figures are licensed under <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>; code is licensed under the <a href="https://github.com/Inspiration-Overflow/computational-optics/blob/main/LICENSE">MIT License</a>.';
    main.append(footer);
  }
})();