
(function () {
    // 1. 圖片載入失敗時，切換成文字備援
    document.querySelectorAll("img[data-fallback]").forEach(function (img) {
        function hide() {
            var frame = img.closest("[data-scene], [data-portrait], [data-item]");

            img.remove();

            if (!frame) {
                return;
            }

            frame.classList.remove("has-image");
            frame.classList.add("is-fallback");

            if (frame.hasAttribute("data-item") && !frame.querySelector(".rune")) {
                var rune = document.createElement("span");
                rune.className = "rune";
                rune.textContent = "物";
                frame.insertBefore(rune, frame.firstChild);
            }
        }

        if (img.complete && img.naturalWidth === 0) {
            hide();
        }

        img.addEventListener("error", hide);
    });

    // 2. 設定 HP、SAN、敵人生命條的寬度
    document.querySelectorAll(".meter-fill[data-width]").forEach(function (meter) {
        var rawValue = meter.dataset.width.trim();
        var value = Number(rawValue);

        if (rawValue === "" || !Number.isFinite(value)) {
            return;
        }

        var percentage = Math.max(0, Math.min(100, value));
        meter.style.width = percentage + "%";
    });

    // 3. 自動捲動至最新遊戲紀錄
    var log = document.querySelector("[data-log]");

    if (log) {
        log.scrollTop = log.scrollHeight;
    }

    // 4. 防止表單重複提交
    document.querySelectorAll("form[data-game-form]").forEach(function (form) {
        form.addEventListener("submit", function (event) {
            if (form.dataset.submitted === "1") {
                event.preventDefault();
                return;
            }

            form.dataset.submitted = "1";
        });
    });
})();
