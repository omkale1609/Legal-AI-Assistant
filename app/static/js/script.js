
document.addEventListener("DOMContentLoaded", () => {
    "use strict";

    const $ = (id) => document.getElementById(id);

    const API = {
        documents: "/documents",
        upload: "/upload",
        ask: "/ask",
        summary: (filename) =>
            `/documents/${encodeURIComponent(filename)}/summary`,
        risk: (filename) =>
            `/documents/${encodeURIComponent(filename)}/risk-analysis`,
        clauses: (filename) =>
            `/documents/${encodeURIComponent(filename)}/clause-analysis`,
        compare: "/compare",
        generateReport: "/reports/generate",
        reports: "/reports"
    };

    let documents = [];
    let selectedDocument = null;

    let isUploading = false;
    let isAsking = false;
    let isComparing = false;
    let isGeneratingReport = false;

    const pageSections = [
        "dashboard-overview",
        "upload-section",
        "chatbot-section",
        "ai-tools-section",
        "dashboard-secondary-links"
    ];

    const workspacePages = [
        "library-page",
        "summary-page",
        "clause-page",
        "risk-page",
        "comparison-page"
    ];

    // --------------------------------------------------
    // COMMON HELPERS
    // --------------------------------------------------

    function escapeHTML(value) {
        return String(value ?? "").replace(/[&<>"']/g, (char) => ({
            "&": "&amp;",
            "<": "&lt;",
            ">": "&gt;",
            '"': "&quot;",
            "'": "&#039;"
        })[char]);
    }

    function showStatus(element, message, type = "info") {
        if (!element) return;

        element.textContent = message;
        element.className = `status-message status-${type}`;
        element.hidden = false;
    }

    function clearStatus(element) {
        if (!element) return;

        element.textContent = "";
        element.hidden = true;
        element.className = "status-message";
    }

    function setLoading(button, loading, originalText = "Submit") {
        if (!button) return;

        if (loading) {
            button.dataset.originalText = button.innerHTML;
            button.disabled = true;
            button.innerHTML =
                '<i class="fa-solid fa-spinner fa-spin"></i> Processing...';
        } else {
            button.disabled = false;

            if (button.dataset.originalText) {
                button.innerHTML = button.dataset.originalText;
                delete button.dataset.originalText;
            } else {
                button.textContent = originalText;
            }
        }
    }

    async function requestJSON(url, options = {}) {
        const response = await fetch(url, {
            credentials: "same-origin",
            ...options,
            headers: {
                "Accept": "application/json",
                ...(options.body instanceof FormData
                    ? {}
                    : { "Content-Type": "application/json" }),
                ...(options.headers || {})
            }
        });

        const contentType = response.headers.get("content-type") || "";

        let data;

        if (contentType.includes("application/json")) {
            data = await response.json();
        } else {
            const message = await response.text();
            data = { detail: message };
        }

        if (!response.ok) {
            throw new Error(
                data.detail || data.message || "Something went wrong."
            );
        }

        return data;
    }

    function renderRiskAnalysis(data) {
        if (!data || typeof data !== "object") return "<p>No risk analysis available.</p>";
        const risks = Array.isArray(data.risks) ? data.risks : [];
        const items = (values) => values.length
            ? `<ul>${values.map(v => `<li>${escapeHTML(typeof v === "object" ? Object.values(v).join(" — ") : v)}</li>`).join("")}</ul>`
            : '<p class="analysis-empty">None identified.</p>';
        const score = Math.max(0, Math.min(100, Number(data.risk_score) || 0));
        const level = ["Low", "Medium", "High"].includes(data.overall_risk) ? data.overall_risk : "Not specified";
        return `
          <section class="analysis-card risk-overview-card">
            <div class="analysis-card-heading"><div><span class="analysis-eyebrow">OVERALL ASSESSMENT</span><h2>${escapeHTML(level)} Risk</h2></div><strong class="risk-score">${score}<small>/100</small></strong></div>
            <div class="risk-score-track"><span style="width:${score}%"></span></div>
            <p>${escapeHTML(data.summary || "No summary provided.")}</p>
          </section>
          <section class="analysis-card"><h2>Identified Risks <span class="analysis-count">${risks.length}</span></h2>
            ${risks.length ? risks.map((r,i) => `<article class="analysis-result-item"><div class="analysis-item-top"><h3>${i+1}. ${escapeHTML(r.title || "Contract risk")}</h3><span class="risk-level risk-${String(r.level||"unknown").toLowerCase()}">${escapeHTML(r.level || "Unrated")}</span></div><p>${escapeHTML(r.explanation || "No explanation provided.")}</p><p><b>Page:</b> ${escapeHTML(r.page ?? "Not specified")}</p><div class="analysis-advice"><b>Recommendation</b><p>${escapeHTML(r.recommendation || "Not provided.")}</p></div>${r.suggested_wording ? `<div class="analysis-wording"><b>Suggested wording</b><p>${escapeHTML(r.suggested_wording)}</p></div>` : ""}</article>`).join("") : '<p class="analysis-empty">No specific risks were identified.</p>'}
          </section>
          <div class="analysis-two-column"><section class="analysis-card"><h2>Positive Points</h2>${items(Array.isArray(data.positive_points)?data.positive_points:[])}</section><section class="analysis-card"><h2>Missing Protections</h2>${items(Array.isArray(data.missing_protections)?data.missing_protections:[])}</section></div>
          <section class="analysis-card"><h2>General Recommendations</h2>${items(Array.isArray(data.general_recommendations)?data.general_recommendations:[])}</section>`;
    }

    function renderClauseAnalysis(data) {
        if (!data || typeof data !== "object") return "<p>No clause analysis available.</p>";
        const important = Array.isArray(data.important_clauses) ? data.important_clauses : [];
        const missing = Array.isArray(data.missing_clauses) ? data.missing_clauses : [];
        const unclear = Array.isArray(data.unclear_clauses) ? data.unclear_clauses : [];
        const section = (title, rows, fields) => `<section class="analysis-card"><h2>${title} <span class="analysis-count">${rows.length}</span></h2>${rows.length ? rows.map((r,i) => `<article class="analysis-result-item"><h3>${i+1}. ${escapeHTML(r.name || title)}</h3>${fields.map(([label,key]) => r[key] ? `<p><b>${label}:</b> ${escapeHTML(r[key])}</p>` : "").join("")}</article>`).join("") : '<p class="analysis-empty">No items identified.</p>'}</section>`;
        return `<section class="analysis-card"><span class="analysis-eyebrow">CONTRACT REVIEW</span><h2>Clause Analysis Summary</h2><p>${escapeHTML(data.summary || "No summary provided.")}</p></section>${section("Important Clauses",important,[["Explanation","explanation"],["Risk Level","risk_level"],["Page","page"],["Observation","observation"]])}${section("Missing Clauses",missing,[["Why it matters","importance"],["Recommendation","recommendation"]])}${section("Unclear Clauses",unclear,[["Problem","problem"],["Suggested improvement","suggestion"]])}`;
    }

    function renderMarkdown(value) {
        const text = typeof value === "string"
            ? value
            : JSON.stringify(value, null, 2);

        if (window.marked && window.DOMPurify) {
            return DOMPurify.sanitize(marked.parse(text));
        }

        return `<pre>${escapeHTML(text)}</pre>`;
    }

    function getFilename(documentItem) {
        return documentItem?.filename ||
            documentItem?.stored_filename ||
            documentItem?.original_filename ||
            null;
    }

    function getDocumentDetails(filename) {
        return documents.find(
            (item) => getFilename(item) === filename
        );
    }

    function getDocumentName(filename) {
        const item = getDocumentDetails(filename);

        return item?.original_filename ||
            item?.filename ||
            filename ||
            "No document selected";
    }

    function requireSelectedDocument() {
        if (!selectedDocument) {
            alert("Please select a document from Document Library first.");
            return false;
        }

        return true;
    }

    function formatDate(value) {
        if (!value) return "Recently uploaded";

        const date = new Date(value);

        if (Number.isNaN(date.getTime())) return value;

        return date.toLocaleDateString("en-IN", {
            day: "2-digit",
            month: "short",
            year: "numeric"
        });
    }

    function getResultContent(data, keys = []) {
        for (const key of keys) {
            if (data && data[key] !== undefined && data[key] !== null) {
                return data[key];
            }
        }

        return data;
    }

    function renderComparison(value) {
        if (typeof value === "string") return renderMarkdown(value);
        if (!value || typeof value !== "object") {
            return renderMarkdown(String(value ?? "No comparison result returned."));
        }

        const list = (items) => Array.isArray(items) && items.length
            ? `<ul>${items.map(item => `<li>${escapeHTML(typeof item === "object" ? Object.entries(item).map(([k,v]) => `${k}: ${v}`).join(" — ") : item)}</li>`).join("")}</ul>`
            : '<p class="analysis-empty">None identified.</p>';
        const differences = Array.isArray(value.differences) ? value.differences : [];
        const differenceHtml = differences.length
            ? differences.map((item, index) => `<article class="analysis-result-item"><h3>${index + 1}. ${escapeHTML(item.topic || "Difference")}</h3><p><b>Document 1:</b> ${escapeHTML(item.first_document || "Not specified")}</p><p><b>Document 2:</b> ${escapeHTML(item.second_document || "Not specified")}</p><p><b>Impact:</b> ${escapeHTML(item.impact || "Not specified")}</p></article>`).join("")
            : '<p class="analysis-empty">No differences identified.</p>';
        return `<section class="analysis-card"><h2>Comparison Overview</h2><p>${escapeHTML(value.overview || "No overview returned.")}</p></section><section class="analysis-card"><h2>Key Differences</h2>${differenceHtml}</section><section class="analysis-card"><h2>Similarities</h2>${list(value.similarities)}</section><section class="analysis-card"><h2>Changed Terms</h2>${list(value.changed_terms)}</section><section class="analysis-card"><h2>Added Terms</h2>${list(value.added_terms)}</section><section class="analysis-card"><h2>Removed Terms</h2>${list(value.removed_terms)}</section><section class="analysis-card"><h2>Financial Differences</h2>${list(value.financial_differences)}</section><section class="analysis-card"><h2>Date Differences</h2>${list(value.date_differences)}</section><section class="analysis-card"><h2>Important Observations</h2>${list(value.important_observations)}</section>`;
    }

    // --------------------------------------------------
    // WORKSPACE NAVIGATION
    // --------------------------------------------------

    function showDashboardPage(pageId = null) {
        const dashboard = pageSections
            .map((id) => $(id))
            .filter(Boolean);

        const pages = workspacePages
            .map((id) => $(id))
            .filter(Boolean);

        dashboard.forEach((section) => {
            section.hidden = Boolean(pageId);
            section.style.display = pageId ? "none" : "";
        });

        pages.forEach((page) => {
            const active = page.id === pageId;

            page.hidden = !active;
            page.style.display = active ? "block" : "none";
        });

        if (!pageId) {
            history.replaceState(null, "", "/");
            window.scrollTo({ top: 0, behavior: "smooth" });
            return;
        }

        history.replaceState(null, "", `#${pageId}`);
        window.scrollTo({ top: 0, behavior: "smooth" });

        updateSelectedDocumentUI();
    }

    document.querySelectorAll("[data-page]").forEach((button) => {
        button.addEventListener("click", () => {
            const pageId = button.dataset.page;

            if (!workspacePages.includes(pageId)) return;

            if (
                ["summary-page", "clause-page", "risk-page"].includes(pageId) &&
                !requireSelectedDocument()
            ) {
                return;
            }

            showDashboardPage(pageId);
        });
    });

    document.querySelectorAll(".back-dashboard").forEach((button) => {
        button.addEventListener("click", () => {
            showDashboardPage();
        });
    });

    document.querySelectorAll(".page-open-button").forEach((button) => {
        button.addEventListener("click", () => {
            const pageId = button.dataset.page;

            if (!workspacePages.includes(pageId)) return;

            showDashboardPage(pageId);
        });
    });

    document.querySelectorAll(".sidebar .nav-link").forEach((link) => {
        link.addEventListener("click", (event) => {
            const href = link.getAttribute("href");

            if (!href) return;

            if (href === "/" || href === "/#") {
                event.preventDefault();
                showDashboardPage();
                return;
            }

            if (href.startsWith("/#")) {
                const sectionId = href.substring(2);

                if (sectionId === "library-section") {
                    event.preventDefault();
                    showDashboardPage("library-page");
                    return;
                }

                if (sectionId === "comparison-section") {
                    event.preventDefault();
                    showDashboardPage("comparison-page");
                    return;
                }


                event.preventDefault();
                showDashboardPage();

                setTimeout(() => {
                    $(sectionId)?.scrollIntoView({
                        behavior: "smooth",
                        block: "start"
                    });
                }, 100);
            }
        });
    });

    // --------------------------------------------------
    // SELECTED DOCUMENT
    // --------------------------------------------------

    function updateSelectedDocumentUI() {
        const selectedName = getDocumentName(selectedDocument);

        const status = $("selectedDocumentStatus");
        const indicator = $("selectedDocumentIndicator");
        const chatName = $("chatDocumentName");
        const chatSelect = $("chatDocumentSelect");

        if (status) {
            status.textContent = selectedDocument
                ? `Selected document: ${selectedName}`
                : "Please select a document.";
        }

        if (indicator) {
            indicator.textContent = selectedDocument
                ? selectedName
                : "No document selected";
        }

        if (chatName) {
            chatName.textContent = selectedName;
        }

        if (chatSelect && selectedDocument) {
            chatSelect.value = selectedDocument;
        }

        const metadata = $("summaryMetadata");

        if (metadata) {
            metadata.textContent = selectedDocument
                ? `Selected document: ${selectedName}`
                : "No document selected";
        }

        const selectedLabels = document.querySelectorAll(
            "[data-selected-document]"
        );

        selectedLabels.forEach((element) => {
            element.textContent = selectedName;
        });
    }

    function selectDocument(filename) {
        if (!filename) return;

        selectedDocument = filename;

        updateSelectedDocumentUI();
        renderDocuments();
        populateDocumentSelectors();
        updateChatAvailability();
    }

    // --------------------------------------------------
    // DOCUMENT SELECT OPTIONS
    // --------------------------------------------------

    function populateSelect(select, includeAll = false) {
        if (!select) return;

        const previousValue = select.value;

        select.innerHTML = includeAll
            ? '<option value="">All Documents</option>'
            : '<option value="">Select a document</option>';

        documents.forEach((item) => {
            const filename = getFilename(item);

            if (!filename) return;

            const option = window.document.createElement("option");
            option.value = filename;
            option.textContent =
                item.original_filename || filename;

            select.appendChild(option);
        });

        if (
            previousValue &&
            documents.some((item) => getFilename(item) === previousValue)
        ) {
            select.value = previousValue;
        } else if (
            selectedDocument &&
            documents.some((item) => getFilename(item) === selectedDocument)
        ) {
            select.value = selectedDocument;
        }
    }

    function populateDocumentSelectors() {
        populateSelect($("chatDocumentSelect"));
        populateSelect($("firstDocumentSelect"));
        populateSelect($("secondDocumentSelect"));
        populateSelect($("reportDocumentSelect"));
    }

    // --------------------------------------------------
    // DOCUMENT LIBRARY
    // --------------------------------------------------

    function renderDocuments() {
        const container = $("documentList");
        const count = $("documentCount");

        if (count) {
            count.textContent = documents.length;
        }

        if (!container) return;

        if (!documents.length) {
            container.innerHTML = `
                <div class="empty-state">
                    <i class="fa-solid fa-folder-open"></i>
                    <h3>No documents found</h3>
                    <p>Upload a PDF or DOCX document to get started.</p>
                </div>
            `;
            return;
        }

        container.innerHTML = documents.map((item) => {
            const filename = getFilename(item);
            const originalName =
                item.original_filename || filename;

            const active = filename === selectedDocument;

            return `
                <div class="document-item ${active ? "selected" : ""}"
                     data-filename="${escapeHTML(filename)}">

                    <div class="document-icon">
                        <i class="fa-solid fa-file-pdf"></i>
                    </div>

                    <div class="document-info">
                        <strong title="${escapeHTML(originalName)}">
                            ${escapeHTML(originalName)}
                        </strong>

                        <span>
                            ${escapeHTML(item.file_type || "Document")}
                            · ${escapeHTML(item.total_pages ?? item.pages ?? 0)} pages
                        </span>

                        <small>
                            ${escapeHTML(formatDate(item.uploaded_at))}
                        </small>
                    </div>

                    <div class="document-actions">
                        <button type="button"
                                class="document-select-button"
                                data-action="select"
                                data-filename="${escapeHTML(filename)}"
                                title="Select document">
                            <i class="fa-solid fa-check"></i>
                        </button>

                        <button type="button"
                                data-action="view"
                                data-filename="${escapeHTML(filename)}"
                                title="View document">
                            <i class="fa-solid fa-eye"></i>
                        </button>

                        <button type="button"
                                data-action="delete"
                                data-filename="${escapeHTML(filename)}"
                                title="Delete document">
                            <i class="fa-solid fa-trash"></i>
                        </button>
                    </div>
                </div>
            `;
        }).join("");
    }

    async function loadDocuments() {
        const status = $("documentListStatus");

        showStatus(status, "Loading documents...", "info");

        try {
            const data = await requestJSON(API.documents);

            documents = Array.isArray(data)
                ? data
                : data.documents || [];

            if (
                selectedDocument &&
                !documents.some(
                    (item) => getFilename(item) === selectedDocument
                )
            ) {
                selectedDocument = null;
            }

            if (!selectedDocument && documents.length) {
                selectedDocument = getFilename(documents[0]);
            }

            renderDocuments();
            populateDocumentSelectors();
            updateSelectedDocumentUI();
            updateDashboardStats();
            updateChatAvailability();

            showStatus(
                status,
                `${documents.length} document(s) loaded.`,
                "success"
            );

            return documents;
        } catch (error) {
            documents = [];
            renderDocuments();
            populateDocumentSelectors();
            updateDashboardStats();
            updateChatAvailability();
            showStatus(status, `Could not load documents: ${error.message}`, "error");
            return [];
        }
    }

    function updateDashboardStats() {
        const totalDocuments = $("totalDocuments");
        const totalAnalyzed = $("totalAnalyzed");
        const totalPending = $("totalPending");

        const analyzed = documents.filter(
            (item) => item.analyzed === true || item.has_analysis === true
        ).length;
        const pending = Math.max(0, documents.length - analyzed);

        if (totalDocuments) totalDocuments.textContent = documents.length;
        if (totalAnalyzed) totalAnalyzed.textContent = analyzed;
        if (totalPending) totalPending.textContent = pending;
    }

    function updateChatAvailability() {
        const hasDocuments = documents.length > 0;
        const select = $("chatDocumentSelect");
        const question = $("questionInput");
        const send = $("askButton");
        const name = $("chatDocumentName");

        if (select) select.disabled = !hasDocuments;
        if (question) {
            question.disabled = !hasDocuments;
            question.placeholder = hasDocuments
                ? "Ask anything about your selected legal document..."
                : "Upload a document to activate the Legal AI Assistant...";
        }
        if (send) send.disabled = !hasDocuments;
        document.querySelectorAll(".suggestion-chip").forEach((chip) => {
            chip.disabled = !hasDocuments;
        });
        if (name && !hasDocuments) name.textContent = "No document uploaded";
    }

    const documentList = $("documentList");

    if (documentList) {
        documentList.addEventListener("click", async (event) => {
            const button = event.target.closest("[data-action]");
            if (!button) return;

            const filename = button.dataset.filename;
            const action = button.dataset.action;

            if (!filename) return;

            if (action === "select") {
                selectDocument(filename);
            }

            if (action === "view") {
                window.open(
                    `/view/${encodeURIComponent(filename)}`,
                    "_blank",
                    "noopener"
                );
            }

            if (action === "delete") {
                await deleteDocument(filename);
            }
        });
    }

    async function deleteDocument(filename) {
        const name = getDocumentName(filename);

        if (!confirm(`Delete "${name}" permanently?`)) return;

        try {
            await requestJSON(
                `/documents/${encodeURIComponent(filename)}`,
                { method: "DELETE" }
            );

            if (selectedDocument === filename) {
                selectedDocument = null;
            }

            await loadDocuments();

            alert("Document deleted successfully.");
        } catch (error) {
            alert(error.message);
        }
    }

    const refreshDocuments = $("refreshDocumentList");

    if (refreshDocuments) {
        refreshDocuments.addEventListener("click", loadDocuments);
    }

    const searchInput = $("documentSearch");

    if (searchInput) {
        searchInput.addEventListener("input", () => {
            const query = searchInput.value.trim().toLowerCase();

            document.querySelectorAll(".document-item").forEach((item) => {
                const text = item.textContent.toLowerCase();
                item.style.display = text.includes(query) ? "" : "none";
            });
        });
    }

    // --------------------------------------------------
    // CHAT DOCUMENT SELECT
    // --------------------------------------------------

    const chatDocumentSelect = $("chatDocumentSelect");

    if (chatDocumentSelect) {
        chatDocumentSelect.addEventListener("change", () => {
            selectDocument(chatDocumentSelect.value);
        });
    }

    // --------------------------------------------------
    // FILE UPLOAD
    // --------------------------------------------------

    const uploadForm = $("uploadForm");
    const fileInput = $("documentFile");
    const uploadButton = $("uploadButton");
    const uploadStatus = $("uploadStatus");

    function displaySelectedFile(file) {
        const info = $("selectedFileInfo");
        const name = $("selectedFileName");
        const size = $("selectedFileSize");

        if (!file) {
            if (info) info.hidden = true;
            return;
        }

        if (name) name.textContent = file.name;

        if (size) {
            size.textContent =
                `${(file.size / (1024 * 1024)).toFixed(2)} MB`;
        }

        if (info) info.hidden = false;
    }

    if (fileInput) {
        fileInput.addEventListener("change", () => {
            displaySelectedFile(fileInput.files?.[0]);
        });
    }

    const removeFileButton = $("removeSelectedFile");

    if (removeFileButton) {
        removeFileButton.addEventListener("click", () => {
            if (fileInput) fileInput.value = "";
            displaySelectedFile(null);
            clearStatus(uploadStatus);
        });
    }

    const dropzone = document.querySelector(".upload-dropzone");

    if (dropzone && fileInput) {
        ["dragenter", "dragover"].forEach((eventName) => {
            dropzone.addEventListener(eventName, (event) => {
                event.preventDefault();
                dropzone.classList.add("drag-over");
            });
        });

        ["dragleave", "drop"].forEach((eventName) => {
            dropzone.addEventListener(eventName, (event) => {
                event.preventDefault();
                dropzone.classList.remove("drag-over");
            });
        });

        dropzone.addEventListener("drop", (event) => {
            const files = event.dataTransfer?.files;

            if (!files?.length) return;

            fileInput.files = files;
            displaySelectedFile(files[0]);
        });
    }

    if (uploadForm) {
        uploadForm.addEventListener("submit", async (event) => {
            event.preventDefault();

            if (isUploading) return;

            const file = fileInput?.files?.[0];

            if (!file) {
                showStatus(uploadStatus, "Please select a file.", "error");
                return;
            }

            const extension = file.name.split(".").pop().toLowerCase();

            if (!["pdf", "docx"].includes(extension)) {
                showStatus(
                    uploadStatus,
                    "Only PDF and DOCX files are allowed.",
                    "error"
                );
                return;
            }

            if (file.size > 10 * 1024 * 1024) {
                showStatus(
                    uploadStatus,
                    "Maximum file size is 10 MB.",
                    "error"
                );
                return;
            }

            if (file.size === 0) {
                showStatus(uploadStatus, "The selected file is empty.", "error");
                return;
            }

            isUploading = true;
            setLoading(uploadButton, true);

            showStatus(
                uploadStatus,
                "Uploading and processing document...",
                "info"
            );

            try {
                const formData = new FormData();
                formData.append("file", file);

                const data = await requestJSON(API.upload, {
                    method: "POST",
                    body: formData
                });

                await loadDocuments();

                if (data.filename) {
                    selectDocument(data.filename);
                }

                uploadForm.reset();
                displaySelectedFile(null);

                showStatus(
                    uploadStatus,
                    data.message || "Document uploaded successfully.",
                    "success"
                );

            } catch (error) {
                showStatus(uploadStatus, error.message, "error");
            } finally {
                isUploading = false;
                setLoading(uploadButton, false);
            }
        });
    }

    // --------------------------------------------------
    // SUMMARY ANALYSIS
    // --------------------------------------------------

    async function runSummary() {
        if (!requireSelectedDocument()) return;

        const button = $("runSummaryAction") || $("summarizeButton");
        const status = $("summaryStatus");
        const output = $("summaryOutput");
        const card = $("summaryCard");

        setLoading(button, true);
        showStatus(status, "Generating document summary...", "info");

        if (output) output.innerHTML = "";
        if (card) card.hidden = false;

        try {
            const data = await requestJSON(
                API.summary(selectedDocument),
                { method: "POST" }
            );

            const result = getResultContent(data, [
                "summary",
                "result",
                "content"
            ]);

            if (output) {
                output.innerHTML = renderMarkdown(result);
            }

            showStatus(status, "Summary generated successfully.", "success");

        } catch (error) {
            showStatus(status, error.message, "error");
        } finally {
            setLoading(button, false);
        }
    }

    $("runSummaryAction")?.addEventListener("click", runSummary);
    $("summarizeButton")?.addEventListener("click", () => {
        if (requireSelectedDocument()) {
            showDashboardPage("summary-page");
            runSummary();
        }
    });

    // --------------------------------------------------
    // RISK ANALYSIS
    // --------------------------------------------------

    async function runRiskAnalysis() {
        if (!requireSelectedDocument()) return;

        const button = $("runRiskAction") || $("riskAnalysisButton");
        const status = $("riskStatus");
        const output = $("riskResults");

        setLoading(button, true);
        showStatus(status, "Analyzing document risks...", "info");

        if (output) output.innerHTML = "";

        try {
            const data = await requestJSON(
                API.risk(selectedDocument),
                { method: "POST" }
            );

            const result = getResultContent(data, [
                "analysis",
                "risk_analysis",
                "result"
            ]);

            if (output) {
                output.innerHTML = renderRiskAnalysis(result);
            }

            showStatus(status, "Risk analysis completed.", "success");

        } catch (error) {
            showStatus(status, error.message, "error");
        } finally {
            setLoading(button, false);
        }
    }

    $("runRiskAction")?.addEventListener("click", runRiskAnalysis);

    $("riskAnalysisButton")?.addEventListener("click", () => {
        if (!requireSelectedDocument()) return;

        showDashboardPage("risk-page");
        runRiskAnalysis();
    });

    // --------------------------------------------------
    // CLAUSE ANALYSIS
    // --------------------------------------------------

    async function runClauseAnalysis() {
        if (!requireSelectedDocument()) return;

        const button = $("runClauseAction") || $("clauseAnalysisButton");
        const status = $("clauseStatus");
        const output = $("clauseResults");

        setLoading(button, true);
        showStatus(status, "Analyzing contract clauses...", "info");

        if (output) output.innerHTML = "";

        try {
            const data = await requestJSON(
                API.clauses(selectedDocument),
                { method: "POST" }
            );

            const result = getResultContent(data, [
                "analysis",
                "clause_analysis",
                "result"
            ]);

            if (output) {
                output.innerHTML = renderClauseAnalysis(result);
            }

            showStatus(status, "Clause analysis completed.", "success");

        } catch (error) {
            showStatus(status, error.message, "error");
        } finally {
            setLoading(button, false);
        }
    }

    $("runClauseAction")?.addEventListener("click", runClauseAnalysis);

    $("clauseAnalysisButton")?.addEventListener("click", () => {
        if (!requireSelectedDocument()) return;

        showDashboardPage("clause-page");
        runClauseAnalysis();
    });

    // --------------------------------------------------
    // DOCUMENT COMPARISON
    // --------------------------------------------------

    const comparisonForm = $("comparisonForm");

    if (comparisonForm) {
        comparisonForm.addEventListener("submit", async (event) => {
            event.preventDefault();

            if (isComparing) return;

            const first = $("firstDocumentSelect")?.value;
            const second = $("secondDocumentSelect")?.value;

            const status = $("comparisonStatus");
            const output = $("comparisonResults");
            const button =
                $("compareDocumentsButton") ||
                comparisonForm.querySelector('[type="submit"]');

            if (!first || !second) {
                showStatus(
                    status,
                    "Please select both documents.",
                    "error"
                );
                return;
            }

            if (first === second) {
                showStatus(
                    status,
                    "Please select two different documents.",
                    "error"
                );
                return;
            }

            isComparing = true;
            setLoading(button, true);
            showStatus(status, "Comparing documents...", "info");

            if (output) output.innerHTML = "";

            try {
                const data = await requestJSON(API.compare, {
                    method: "POST",
                    body: JSON.stringify({
                        first_filename: first,
                        second_filename: second
                    })
                });

                const result = getResultContent(data, [
                    "comparison",
                    "analysis",
                    "result"
                ]);

                if (output) {
                    output.innerHTML = renderComparison(result);
                }

                showStatus(
                    status,
                    "Document comparison completed.",
                    "success"
                );

            } catch (error) {
                showStatus(status, error.message, "error");
            } finally {
                isComparing = false;
                setLoading(button, false);
            }
        });
    }

    // --------------------------------------------------
    // LEGAL AI CHATBOT
    // --------------------------------------------------

    const chatForm = $("chatForm");
    const questionInput = $("questionInput");
    const answerCard = $("answerCard");
    const answerOutput = $("answerOutput");
    const sourcesOutput = $("sourcesOutput");
    const questionStatus = $("questionStatus");
    const askButton = $("askButton");

    function renderSources(sources) {
        if (!sourcesOutput) return;

        if (!Array.isArray(sources) || !sources.length) {
            sourcesOutput.innerHTML = "";
            return;
        }

        sourcesOutput.innerHTML = `
            <h4>Document Sources</h4>
            <div class="source-list">
                ${sources.map((source) => {
                    const page = source.page || source.page_number || "";
                    const filename = source.filename || "";
                    const snippet = source.snippet || source.content || "";

                    return `
                        <div class="source-item">
                            <strong>${escapeHTML(filename)}</strong>
                            ${page ? `<span>Page ${escapeHTML(page)}</span>` : ""}
                            ${snippet
                                ? `<p>${escapeHTML(snippet)}</p>`
                                : ""}
                        </div>
                    `;
                }).join("")}
            </div>
        `;
    }

    if (chatForm) {
        chatForm.addEventListener("submit", async (event) => {
            event.preventDefault();

            if (isAsking) return;

            const question = questionInput?.value.trim();

            if (!question) {
                showStatus(
                    questionStatus,
                    "Please enter your legal question.",
                    "error"
                );
                return;
            }

            if (!selectedDocument && chatDocumentSelect?.value) {
                selectedDocument = chatDocumentSelect.value;
            }

            isAsking = true;
            setLoading(askButton, true);

            showStatus(
                questionStatus,
                "AI is analyzing your question...",
                "info"
            );

            if (answerCard) answerCard.hidden = false;
            if (answerOutput) answerOutput.innerHTML = "";
            if (sourcesOutput) sourcesOutput.innerHTML = "";

            try {
                const data = await requestJSON(API.ask, {
                    method: "POST",
                    body: JSON.stringify({
                        question,
                        filename: selectedDocument
                    })
                });

                const answer = data.answer || data.response || data.result;

                if (answerOutput) {
                    answerOutput.innerHTML = renderMarkdown(
                        answer || "No answer was returned."
                    );
                }

                renderSources(data.sources || data.citations || []);

                showStatus(
                    questionStatus,
                    "Answer generated successfully.",
                    "success"
                );

                if (questionInput) questionInput.value = "";

            } catch (error) {
                showStatus(questionStatus, error.message, "error");
            } finally {
                isAsking = false;
                setLoading(askButton, false);
            }
        });
    }

    // --------------------------------------------------
    // CHAT SUGGESTIONS
    // --------------------------------------------------

    document.querySelectorAll(".suggestion-chip").forEach((chip) => {
        chip.addEventListener("click", () => {
            if (!questionInput) return;

            questionInput.value =
                chip.dataset.question || chip.textContent.trim();

            questionInput.focus();
        });
    });

    // --------------------------------------------------
    // REPORT GENERATION
    // --------------------------------------------------

    const reportForm = $("reportForm");

    if (reportForm) {
        reportForm.addEventListener("submit", async (event) => {
            event.preventDefault();

            if (isGeneratingReport) return;

            const filename = $("reportDocumentSelect")?.value;
            const reportType = $("reportType")?.value;
            const reportFormat = $("reportFormat")?.value || "pdf";

            const status = $("reportStatus");

            const button =
                $("generateReportButton") ||
                reportForm.querySelector('[type="submit"]');

            if (!filename) {
                showStatus(
                    status,
                    "Please select a document.",
                    "error"
                );
                return;
            }

            isGeneratingReport = true;
            setLoading(button, true);

            showStatus(status, "Generating report...", "info");

            try {
                const data = await requestJSON(API.generateReport, {
                    method: "POST",
                    body: JSON.stringify({
                        filename,
                        report_type: reportType || "summary",
                        report_format: reportFormat
                    })
                });

                showStatus(
                    status,
                    "Report generated successfully.",
                    "success"
                );

                const downloadUrl =
                    data.download_url ||
                    data.url ||
                    data.download;

                if (downloadUrl) {
                    window.location.href = downloadUrl;
                }

                await loadReportHistory();

            } catch (error) {
                showStatus(status, error.message, "error");
            } finally {
                isGeneratingReport = false;
                setLoading(button, false);
            }
        });
    }

    // --------------------------------------------------
    // REPORT HISTORY
    // --------------------------------------------------

    async function loadReportHistory() {
        const container = $("reportHistory");
        if (!container) return;

        try {
            const data = await requestJSON(API.reports);

            const reports = Array.isArray(data)
                ? data
                : data.reports || [];

            if (!reports.length) {
                container.innerHTML = `
                    <div class="empty-state">
                        <p>No reports generated yet.</p>
                    </div>
                `;
                return;
            }

            container.innerHTML = reports.map((report) => {
                const reportId = report.id || report.report_id;
                const title = report.filename ||
                    report.title ||
                    "Legal Report";

                return `
                    <div class="report-item">
                        <div>
                            <strong>${escapeHTML(title)}</strong>
                            <small>
                                ${escapeHTML(formatDate(report.created_at))}
                            </small>
                        </div>

                        ${reportId ? `
                            <a href="/reports/${encodeURIComponent(reportId)}/download"
                               class="report-download-link">
                                <i class="fa-solid fa-download"></i>
                                Download
                            </a>
                        ` : ""}
                    </div>
                `;
            }).join("");

        } catch (error) {
            container.innerHTML = `
                <p class="status-error">
                    ${escapeHTML(error.message)}
                </p>
            `;
        }
    }

    $("refreshReportsButton")?.addEventListener(
        "click",
        loadReportHistory
    );

    // --------------------------------------------------
    // INITIALIZATION
    // --------------------------------------------------

    const currentDate = $("currentDate");

    if (currentDate) {
        currentDate.textContent = new Date().toLocaleDateString(
            "en-IN",
            {
                weekday: "long",
                day: "2-digit",
                month: "long",
                year: "numeric"
            }
        );
    }

    updateSelectedDocumentUI();
    updateChatAvailability();
    loadDocuments();

    // Report history is fetched only on the dedicated Reports page.
    if ($("reportHistory")) {
        loadReportHistory();
    }

    // Restore workspace from URL hash when appropriate.
    const initialHash = window.location.hash.replace("#", "");

    if (workspacePages.includes(initialHash)) {
        showDashboardPage(initialHash);
    } else {
        showDashboardPage();
    }
});
