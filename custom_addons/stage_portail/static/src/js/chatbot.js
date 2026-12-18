/* Chatbot du site StageConnect (WF2) : bulle de discussion reliée à Odoo puis à n8n + Gemini. */
(function () {
    "use strict";
    const STORE = "stageconnect_chatbot";
    const WELCOME = "Bonjour ! Je suis l'assistant StageConnect. Je peux vous aider à trouver un stage, " +
        "suivre votre candidature (avec votre e-mail et votre référence CAND-…), répondre sur les conventions " +
        "ou mettre votre entreprise en contact avec nous.";
    const SUGGESTIONS = [
        "Je cherche un stage rémunéré à Sousse",
        "Où en est ma candidature ?",
        "Mon entreprise veut accueillir des stagiaires",
    ];

    function load() {
        try { return JSON.parse(window.localStorage.getItem(STORE)) || {}; } catch (e) { return {}; }
    }
    function save(state) {
        try { window.localStorage.setItem(STORE, JSON.stringify(state)); } catch (e) { /* stockage indisponible */ }
    }
    function escapeHtml(text) {
        return String(text).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
    }
    function format(text) {
        // Texte sûr : on échappe tout, puis on rend cliquables les liens et les adresses /stages/...
        return escapeHtml(text)
            .replace(/(https?:\/\/[^\s<]+)/g, '<a href="$1" target="_blank" rel="noopener">$1</a>')
            .replace(/(^|\s)(\/(stages|entreprises)(\/\d+)?)/g, '$1<a href="$2">$2</a>')
            .replace(/\n/g, "<br/>");
    }

    function init() {
        if (!document.getElementById("wrapwrap") || document.querySelector(".o_sc_chat")) {
            return;
        }
        const state = load();
        state.messages = state.messages || [];

        const root = document.createElement("div");
        root.className = "o_sc_chat";
        root.innerHTML =
            '<button type="button" class="o_sc_chat_toggle" aria-label="Ouvrir l\'assistant">' +
            '<i class="fa fa-comments" title="Assistant"></i><span>Assistant</span></button>' +
            '<div class="o_sc_chat_panel" role="dialog" aria-label="Assistant StageConnect">' +
            '<div class="o_sc_chat_head"><strong>Assistant StageConnect</strong>' +
            '<button type="button" class="o_sc_chat_close" aria-label="Fermer">&times;</button></div>' +
            '<div class="o_sc_chat_body"></div>' +
            '<div class="o_sc_chat_suggest"></div>' +
            '<form class="o_sc_chat_form"><input type="text" maxlength="1000" placeholder="Posez votre question…" ' +
            'aria-label="Votre message" required="required"/>' +
            '<button type="submit" aria-label="Envoyer"><i class="fa fa-paper-plane" title="Envoyer"></i></button></form>' +
            "</div>";
        document.body.appendChild(root);

        const panel = root.querySelector(".o_sc_chat_panel");
        const body = root.querySelector(".o_sc_chat_body");
        const form = root.querySelector(".o_sc_chat_form");
        const input = form.querySelector("input");
        const suggest = root.querySelector(".o_sc_chat_suggest");

        function addBubble(role, text) {
            const div = document.createElement("div");
            div.className = "o_sc_msg o_sc_msg_" + role;
            div.innerHTML = format(text);
            body.appendChild(div);
            body.scrollTop = body.scrollHeight;
            return div;
        }
        function render() {
            body.innerHTML = "";
            addBubble("assistant", WELCOME);
            state.messages.forEach((m) => addBubble(m.role, m.content));
            suggest.style.display = state.messages.length ? "none" : "";
        }
        SUGGESTIONS.forEach((text) => {
            const b = document.createElement("button");
            b.type = "button";
            b.textContent = text;
            b.addEventListener("click", () => send(text));
            suggest.appendChild(b);
        });

        let busy = false;
        async function send(text) {
            text = (text || "").trim();
            if (!text || busy) {
                return;
            }
            busy = true;
            input.value = "";
            suggest.style.display = "none";
            state.messages.push({ role: "user", content: text });
            addBubble("user", text);
            const wait = addBubble("assistant", "L'assistant réfléchit… (cela peut prendre jusqu'à une minute)");
            wait.classList.add("o_sc_msg_wait");
            try {
                const response = await fetch("/stage_chatbot/message", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                        jsonrpc: "2.0", method: "call", id: Date.now(),
                        params: { message: text, session_token: state.token || null },
                    }),
                });
                const data = await response.json();
                const result = data.result || {};
                if (result.session_token) {
                    state.token = result.session_token;
                }
                const reply = result.reply || "Désolé, une erreur est survenue. Réessayez dans un instant.";
                wait.remove();
                state.messages.push({ role: "assistant", content: reply });
                addBubble("assistant", reply);
            } catch (e) {
                wait.remove();
                addBubble("assistant", "Connexion impossible. Vérifiez votre réseau et réessayez.");
            }
            state.messages = state.messages.slice(-30);
            save(state);
            busy = false;
        }

        form.addEventListener("submit", (ev) => { ev.preventDefault(); send(input.value); });
        root.querySelector(".o_sc_chat_toggle").addEventListener("click", () => {
            root.classList.toggle("o_sc_chat_open");
            if (root.classList.contains("o_sc_chat_open")) { input.focus(); }
        });
        root.querySelector(".o_sc_chat_close").addEventListener("click", () => root.classList.remove("o_sc_chat_open"));
        render();
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", init);
    } else {
        init();
    }
})();
