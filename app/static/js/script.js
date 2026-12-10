
document.addEventListener("DOMContentLoaded", () => {

    "use strict";

    // =====================================================
    // 1. ELEMENTS
    // =====================================================

    const $ = (id) => document.getElementById(id);

    const uploadForm = $("uploadForm");
    const documentFile = $("documentFile");
    const uploadStatus = $("uploadStatus");
    const uploadButton = $("uploadButton");
    const uploadDropzone = document.querySelector(".upload-dropzone");

    const selectedFileInfo = $("selectedFileInfo");
    const selectedFileName = $("selectedFileName");
    const selectedFileSize = $("selectedFileSize");

    const documentList = $("documentList");
    const documentListStatus = $("documentListStatus");
    const refreshDocumentList = $("refreshDocumentList");
    const documentSearch = $("documentSearch");
    const documentCount = $("documentCount");

    const selectedDocumentStatus = $("selectedDocumentStatus");
    const selectedDocumentIndicator = $("selectedDocumentIndicator");

    const summarizeButton = $("summarizeButton");
    const riskAnalysisButton = $("riskAnalysisButton");
    const clauseAnalysisButton = $("clauseAnalysisButton");

    const summaryStatus = $("summaryStatus");
    const summaryCard = $("summaryCard");
    const summaryMetadata = $("summaryMetadata");

    const riskStatus = $("riskStatus");
    const riskResults = $("riskResults");

    const clauseStatus = $("clauseStatus");
    const clauseResults = $("clauseResults");

    const comparisonForm = $("comparisonForm");
    const firstDocumentSelect = $("firstDocumentSelect");
    const secondDocumentSelect = $("secondDocumentSelect");
    const comparisonStatus = $("comparisonStatus");
    const comparisonResults = $("comparisonResults");
    const compareDocumentsButton = $("compareDocumentsButton");

    const reportForm = $("reportForm");
    const reportDocumentSelect = $("reportDocumentSelect");
    const reportType = $("reportType");
    const reportFormat = $("reportFormat");
    const reportStatus = $("reportStatus");
    const reportHistory = $("reportHistory");
    const refreshReportsButton = $("refreshReportsButton");
    const generateReportButton = $("generateReportButton");

    const chatForm = $("chatForm");
    const questionInput = $("questionInput");
    const askButton = $("askButton");
    const questionStatus = $("questionStatus");
    const answerCard = $("answerCard");
    const answerOutput = $("answerOutput");
    const sourcesOutput = $("sourcesOutput");
    const chatDocumentName = $("chatDocumentName");


    // =====================================================
    // 2. APPLICATION STATE
    // =====================================================

    let documents = [];
    let selectedDocument = null;
    let isUploading = false;
    let isAsking = false;
    let isComparing = false;
    let isGeneratingReport = false;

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


    // =====================================================
    // 3. COMMON HELPERS
    // =====================================================

    function escapeHTML(value) {

        return String(value ?? "").replace(
            /[&<>"']/g,
            character => ({
                "&": "&amp;",
                "<": "&lt;",
                ">": "&gt;",
                '"': "&quot;",
                "'": "&#039;"
            })[character]
        );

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
        element.className = "status-message";
        element.hidden = true;

    }


    function setLoading(button, loading, text = "Processing...") {

        if (!button) return;

        if (loading) {

            if (!button.dataset.originalHTML) {
                button.dataset.originalHTML = button.innerHTML;
            }

            button.disabled = true;

            button.innerHTML = `
                <i class="fas fa-spinner fa-spin"></i>
                ${escapeHTML(text)}
            `;

        } else {

            button.disabled = false;

            if (button.dataset.originalHTML) {

                button.innerHTML = button.dataset.originalHTML;

                delete button.dataset.originalHTML;

            }

        }

    }


    async function requestJSON(url, options = {}) {

        const response = await fetch(url, {
            credentials: "same-origin",
            ...options
        });

        const contentType =
            response.headers.get("content-type") || "";

        let data = {};

        if (contentType.includes("application/json")) {

            data = await response.json();

        } else {

            const responseText = await response.text();

            data = {
                detail: responseText
            };

        }

        if (!response.ok) {

            const message =
                data.detail ||
                data.message ||
                data.error ||
                `Request failed (${response.status})`;

            throw new Error(
                typeof message === "string"
                    ? message
                    : JSON.stringify(message)
            );

        }

        if (data.success === false) {

            throw new Error(
                data.message || "The requested operation failed."
            );

        }

        return data;

    }


    function renderMarkdown(content) {

        const text = String(content ?? "");

        if (window.marked && window.DOMPurify) {

            return DOMPurify.sanitize(
                marked.parse(text)
            );

        }

        return escapeHTML(text).replace(/\n/g, "<br>");

    }


    function getFilename(document) {

        if (typeof document === "string") {
            return document;
        }

        return (
            document?.filename ||
            document?.original_filename ||
            document?.name ||
            ""
        );

    }


    function getDocumentDetails(document) {

        if (typeof document === "string") {

            return {
                filename: document,
                pages: 0,
                chunks: 0,
                uploadedAt: ""
            };

        }

        return {

            filename: getFilename(document),

            pages:
                document?.total_pages ??
                document?.pages ??
                0,

            chunks:
                document?.total_chunks ??
                document?.total_chunks_processed ??
                document?.chunks ??
                0,

            uploadedAt:
                document?.uploaded_at ||
                document?.created_at ||
                ""

        };

    }


    function requireSelectedDocument() {

        if (!selectedDocument) {

            alert(
                "Please select a document from your Document Library."
            );

            return false;

        }

        return true;

    }


    function formatDate(value) {

        if (!value) return "Date unavailable";

        const date = new Date(value);

        if (Number.isNaN(date.getTime())) {
            return String(value);
        }

        return date.toLocaleDateString("en-IN", {
            day: "numeric",
            month: "short",
            year: "numeric"
        });

    }


    // =====================================================
    // 4. DOCUMENT STATISTICS
    // =====================================================

    function updateStatistics() {

        const totalDocuments = $("totalDocuments");
        const totalPages = $("totalPages");
        const totalChunks = $("totalChunks");

        if (totalDocuments) {
            totalDocuments.textContent = documents.length;
        }

        const pages = documents.reduce(
            (sum, doc) =>
                sum + Number(getDocumentDetails(doc).pages || 0),
            0
        );

        const chunks = documents.reduce(
            (sum, doc) =>
                sum + Number(getDocumentDetails(doc).chunks || 0),
            0
        );

        if (totalPages) {
            totalPages.textContent = pages;
        }

        if (totalChunks) {
            totalChunks.textContent = chunks;
        }

    }


    // =====================================================
    // 5. DOCUMENT LIBRARY
    // =====================================================

    async function loadDocuments() {

        if (!documentList) return;

        showStatus(
            documentListStatus,
            "Loading your documents...",
            "info"
        );

        try {

            const data = await requestJSON(API.documents);

            documents = Array.isArray(data)
                ? data
                : data.documents || [];

            // Clear selection if the document no longer exists.

            if (
                selectedDocument &&
                !documents.some(
                    doc => getFilename(doc) === selectedDocument
                )
            ) {

                selectedDocument = null;

                updateSelectedDocumentUI();

            }

            renderDocumentList(
                filterDocuments(documentSearch?.value || "")
            );

            populateDocumentSelectors();

            updateStatistics();

            clearStatus(documentListStatus);

        } catch (error) {

            showStatus(
                documentListStatus,
                error.message,
                "error"
            );

        }

    }


    function renderDocumentList(items) {

        if (!documentList) return;

        if (!items.length) {

            documentList.innerHTML = `
                <div class="empty-library">
                    <i class="fas fa-folder-open"></i>
                    <h3>No documents found</h3>
                    <p>Upload a PDF or DOCX document to get started.</p>
                </div>
            `;

            if (documentCount) {
                documentCount.textContent = "0 documents";
            }

            return;

        }

        if (documentCount) {

            documentCount.textContent =
                `${items.length} document${items.length === 1 ? "" : "s"}`;

        }

        documentList.innerHTML = items.map(doc => {

            const details = getDocumentDetails(doc);

            const filename = details.filename;

            const isSelected =
                filename === selectedDocument;

            const extension =
                filename.split(".").pop().toLowerCase();

            const icon =
                extension === "pdf"
                    ? "fa-file-pdf"
                    : "fa-file-word";

            const pageText =
                details.pages
                    ? `${details.pages} pages`
                    : "Pages unavailable";

            const uploadedText =
                details.uploadedAt
                    ? formatDate(details.uploadedAt)
                    : "";

            return `

                <div
                    class="document-item ${isSelected ? "selected" : ""}"
                    data-filename="${escapeHTML(filename)}"
                >

                    <div class="document-icon">
                        <i class="fas ${icon}"></i>
                    </div>

                    <div class="document-info">

                        <h3 class="document-name">
                            ${escapeHTML(filename)}
                        </h3>

                        <p class="document-meta">
                            ${escapeHTML(pageText)}
                            ${uploadedText ? " · " + escapeHTML(uploadedText) : ""}
                        </p>

                    </div>

                    <div class="document-actions">

                        <button
                            type="button"
                            class="select-document-button"
                            data-filename="${escapeHTML(filename)}"
                            title="Select document"
                            aria-label="Select ${escapeHTML(filename)}"
                        >
                            <i class="fas fa-check"></i>
                        </button>

                        <a
                            href="/view/${encodeURIComponent(filename)}"
                            target="_blank"
                            rel="noopener noreferrer"
                            title="View document"
                        >
                            <i class="fas fa-eye"></i>
                        </a>

                        <button
                            type="button"
                            class="delete-document-button"
                            data-filename="${escapeHTML(filename)}"
                            title="Delete document"
                            aria-label="Delete ${escapeHTML(filename)}"
                        >
                            <i class="fas fa-trash"></i>
                        </button>

                    </div>

                </div>

            `;

        }).join("");

    }


    function selectDocument(filename) {

        const exists = documents.some(
            doc => getFilename(doc) === filename
        );

        if (!exists) return;

        selectedDocument = filename;

        renderDocumentList(
            filterDocuments(documentSearch?.value || "")
        );

        updateSelectedDocumentUI();

        populateDocumentSelectors();

    }


    function updateSelectedDocumentUI() {

        const selected = Boolean(selectedDocument);

        [
            summarizeButton,
            riskAnalysisButton,
            clauseAnalysisButton
        ].forEach(button => {

            if (button) {
                button.disabled = !selected;
            }

        });

        if (selectedDocumentStatus) {

            selectedDocumentStatus.innerHTML = selected
                ? `
                    <i class="fas fa-circle-check"></i>
                    Selected document:
                    <strong>${escapeHTML(selectedDocument)}</strong>
                `
                : `
                    <i class="fas fa-circle-info"></i>
                    Select a document to use the AI tools below.
                `;

        }

        if (selectedDocumentIndicator) {

            selectedDocumentIndicator.textContent =
                selectedDocument || "No document selected";

        }

        if (chatDocumentName) {

            chatDocumentName.textContent =
                selectedDocument ||
                "Select a document from your library";

        }

        updateChatButton();

    }


    function filterDocuments(query) {

        const search = query.trim().toLowerCase();

        if (!search) return documents;

        return documents.filter(doc => {

            return getFilename(doc)
                .toLowerCase()
                .includes(search);

        });

    }


    documentList?.addEventListener("click", async event => {

        const selectButton =
            event.target.closest(".select-document-button");

        const deleteButton =
            event.target.closest(".delete-document-button");

        if (selectButton) {

            selectDocument(selectButton.dataset.filename);

            return;

        }

        if (deleteButton) {

            await deleteDocument(
                deleteButton.dataset.filename
            );

        }

    });


    documentSearch?.addEventListener("input", () => {

        renderDocumentList(
            filterDocuments(documentSearch.value)
        );

    });


    refreshDocumentList?.addEventListener(
        "click",
        loadDocuments
    );


    // =====================================================
    // 6. DOCUMENT SELECTORS
    // =====================================================

    function populateSelect(select, placeholder) {

        if (!select) return;

        const previousValue = select.value;

        select.innerHTML = `
            <option value="">${escapeHTML(placeholder)}</option>
        `;

        documents.forEach(doc => {

            const filename = getFilename(doc);

            if (!filename) return;

            const option = document.createElement("option");

            option.value = filename;
            option.textContent = filename;

            select.appendChild(option);

        });

        if (
            previousValue &&
            [...select.options].some(
                option => option.value === previousValue
            )
        ) {

            select.value = previousValue;

        }

    }


    function populateDocumentSelectors() {

        populateSelect(
            firstDocumentSelect,
            "Select first document"
        );

        populateSelect(
            secondDocumentSelect,
            "Select second document"
        );

        populateSelect(
            reportDocumentSelect,
            "Choose a document"
        );

        if (selectedDocument) {

            if (firstDocumentSelect) {
                firstDocumentSelect.value = selectedDocument;
            }

            if (reportDocumentSelect) {
                reportDocumentSelect.value = selectedDocument;
            }

        }

        updateComparisonButton();

        updateReportButton();

    }


    function updateComparisonButton() {

        if (!compareDocumentsButton) return;

        compareDocumentsButton.disabled = !(
            firstDocumentSelect?.value &&
            secondDocumentSelect?.value &&
            firstDocumentSelect.value !== secondDocumentSelect.value
        );

    }


    function updateReportButton() {

        if (!generateReportButton) return;

        generateReportButton.disabled =
            !documents.length || isGeneratingReport;

    }


    firstDocumentSelect?.addEventListener(
        "change",
        updateComparisonButton
    );

    secondDocumentSelect?.addEventListener(
        "change",
        updateComparisonButton
    );


    // =====================================================
    // 7. FILE SELECTION AND UPLOAD
    // =====================================================

    function validateFile(file) {

        if (!file) {
            return "Please select a document.";
        }

        const extension =
            file.name.split(".").pop().toLowerCase();

        if (!["pdf", "docx"].includes(extension)) {

            return "Only PDF and DOCX files are supported.";

        }

        if (file.size > 10 * 1024 * 1024) {

            return "File size must not exceed 10 MB.";

        }

        if (file.size === 0) {

            return "The selected file is empty.";

        }

        return null;

    }


    function showSelectedFile(file) {

        if (
            !selectedFileInfo ||
            !selectedFileName ||
            !selectedFileSize
        ) {
            return;
        }

        if (!file) {

            selectedFileInfo.hidden = true;

            return;

        }

        selectedFileName.textContent = file.name;

        selectedFileSize.textContent =
            `${(file.size / (1024 * 1024)).toFixed(2)} MB`;

        selectedFileInfo.hidden = false;

    }


    function setFileInput(file) {

        if (!documentFile || !file) return;

        const dataTransfer = new DataTransfer();

        dataTransfer.items.add(file);

        documentFile.files = dataTransfer.files;

        showSelectedFile(file);

    }


    documentFile?.addEventListener("change", () => {

        const file = documentFile.files[0];

        if (!file) {
            showSelectedFile(null);
            return;
        }

        const error = validateFile(file);

        if (error) {

            showStatus(uploadStatus, error, "error");

            documentFile.value = "";

            showSelectedFile(null);

            return;

        }

        clearStatus(uploadStatus);

        showSelectedFile(file);

    });


    $("removeSelectedFile")?.addEventListener("click", () => {

        if (documentFile) {
            documentFile.value = "";
        }

        showSelectedFile(null);

        clearStatus(uploadStatus);

    });


    // Drag and drop upload.

    if (uploadDropzone && documentFile) {

        ["dragenter", "dragover"].forEach(eventName => {

            uploadDropzone.addEventListener(eventName, event => {

                event.preventDefault();

                uploadDropzone.classList.add("drag-active");

            });

        });

        ["dragleave", "drop"].forEach(eventName => {

            uploadDropzone.addEventListener(eventName, event => {

                event.preventDefault();

                uploadDropzone.classList.remove("drag-active");

            });

        });

        uploadDropzone.addEventListener("drop", event => {

            const file = event.dataTransfer?.files?.[0];

            if (!file) return;

            const error = validateFile(file);

            if (error) {

                showStatus(uploadStatus, error, "error");

                return;

            }

            setFileInput(file);

            clearStatus(uploadStatus);

        });

    }


    // Upload form.

    uploadForm?.addEventListener("submit", async event => {

        event.preventDefault();

        if (isUploading) return;

        const file = documentFile?.files?.[0];

        const validationError = validateFile(file);

        if (validationError) {

            showStatus(
                uploadStatus,
                validationError,
                "error"
            );

            return;

        }

        isUploading = true;

        setLoading(
            uploadButton,
            true,
            "Uploading..."
        );

        showStatus(
            uploadStatus,
            "Uploading and processing your document. Please wait...",
            "info"
        );

        try {

            const formData = new FormData();

            formData.append("file", file);

            const data = await requestJSON(API.upload, {

                method: "POST",

                body: formData

            });

            showStatus(
                uploadStatus,
                data.message || "Document uploaded successfully.",
                "success"
            );

            uploadForm.reset();

            showSelectedFile(null);

            await loadDocuments();

            if (data.filename) {
                selectDocument(data.filename);
            }

        } catch (error) {

            showStatus(
                uploadStatus,
                error.message,
                "error"
            );

        } finally {

            isUploading = false;

            setLoading(uploadButton, false);

        }

    });


    // =====================================================
    // 8. DELETE DOCUMENT
    // =====================================================

    async function deleteDocument(filename) {

        const confirmed = window.confirm(
            `Are you sure you want to delete "${filename}"?\n\nThis action cannot be undone.`
        );

        if (!confirmed) return;

        try {

            await requestJSON(
                `/documents/${encodeURIComponent(filename)}`,
                {
                    method: "DELETE"
                }
            );

            if (selectedDocument === filename) {

                selectedDocument = null;

                updateSelectedDocumentUI();

            }

            showStatus(
                documentListStatus,
                "Document deleted successfully.",
                "success"
            );

            await loadDocuments();

        } catch (error) {

            showStatus(
                documentListStatus,
                error.message,
                "error"
            );

        }

    }


    // =====================================================
    // 9. DOCUMENT SUMMARY
    // =====================================================

    summarizeButton?.addEventListener("click", async () => {

        if (!requireSelectedDocument()) return;

        clearStatus(summaryStatus);

        setLoading(
            summarizeButton,
            true,
            "Generating..."
        );

        showStatus(
            summaryStatus,
            "Generating document summary...",
            "info"
        );

        try {

            const data = await requestJSON(
                API.summary(selectedDocument),
                {
                    method: "POST"
                }
            );

            const summary =
                data.summary ||
                data.result ||
                data.content ||
                data;

            if (summaryCard) {

                summaryCard.innerHTML = renderMarkdown(
                    typeof summary === "string"
                        ? summary
                        : JSON.stringify(summary, null, 2)
                );

            }

            if (summaryMetadata) {

                summaryMetadata.innerHTML = `
                    <span>
                        <i class="fas fa-file"></i>
                        ${escapeHTML(selectedDocument)}
                    </span>
                `;

            }

            showStatus(
                summaryStatus,
                "Summary generated successfully.",
                "success"
            );

            $("summary-result-section")?.scrollIntoView({
                behavior: "smooth"
            });

        } catch (error) {

            showStatus(
                summaryStatus,
                error.message,
                "error"
            );

        } finally {

            setLoading(summarizeButton, false);

        }

    });


    // =====================================================
    // 10. RISK ANALYSIS
    // =====================================================

    riskAnalysisButton?.addEventListener("click", async () => {

        if (!requireSelectedDocument()) return;

        setLoading(
            riskAnalysisButton,
            true,
            "Analyzing..."
        );

        showStatus(
            riskStatus,
            "Analyzing document risks...",
            "info"
        );

        try {

            const data = await requestJSON(
                API.risk(selectedDocument),
                {
                    method: "POST"
                }
            );

            const result =
                data.analysis ||
                data.risk_analysis ||
                data.result ||
                data;

            if (riskResults) {

                riskResults.innerHTML = renderMarkdown(
                    typeof result === "string"
                        ? result
                        : JSON.stringify(result, null, 2)
                );

            }

            showStatus(
                riskStatus,
                "Risk analysis completed.",
                "success"
            );

            $("risk-result-section")?.scrollIntoView({
                behavior: "smooth"
            });

        } catch (error) {

            showStatus(
                riskStatus,
                error.message,
                "error"
            );

        } finally {

            setLoading(riskAnalysisButton, false);

        }

    });


    // =====================================================
    // 11. CLAUSE ANALYSIS
    // =====================================================

    clauseAnalysisButton?.addEventListener("click", async () => {

        if (!requireSelectedDocument()) return;

        setLoading(
            clauseAnalysisButton,
            true,
            "Analyzing..."
        );

        showStatus(
            clauseStatus,
            "Extracting and analyzing clauses...",
            "info"
        );

        try {

            const data = await requestJSON(
                API.clauses(selectedDocument),
                {
                    method: "POST"
                }
            );

            const result =
                data.analysis ||
                data.clause_analysis ||
                data.result ||
                data;

            if (clauseResults) {

                clauseResults.innerHTML = renderMarkdown(
                    typeof result === "string"
                        ? result
                        : JSON.stringify(result, null, 2)
                );

            }

            showStatus(
                clauseStatus,
                "Clause analysis completed.",
                "success"
            );

            $("clause-result-section")?.scrollIntoView({
                behavior: "smooth"
            });

        } catch (error) {

            showStatus(
                clauseStatus,
                error.message,
                "error"
            );

        } finally {

            setLoading(clauseAnalysisButton, false);

        }

    });


    // =====================================================
    // 12. DOCUMENT COMPARISON
    // =====================================================

    comparisonForm?.addEventListener("submit", async event => {

        event.preventDefault();

        if (isComparing) return;

        const first = firstDocumentSelect?.value;
        const second = secondDocumentSelect?.value;

        if (!first || !second) {

            showStatus(
                comparisonStatus,
                "Please select both documents.",
                "error"
            );

            return;

        }

        if (first === second) {

            showStatus(
                comparisonStatus,
                "Please select two different documents.",
                "error"
            );

            return;

        }

        isComparing = true;

        setLoading(
            compareDocumentsButton,
            true,
            "Comparing..."
        );

        showStatus(
            comparisonStatus,
            "Comparing the selected documents...",
            "info"
        );

        try {

            const data = await requestJSON(API.compare, {

                method: "POST",

                headers: {
                    "Content-Type": "application/json"
                },

                body: JSON.stringify({

                    first_filename: first,
                    second_filename: second

                })

            });

            const result =
                data.comparison ||
                data.analysis ||
                data.result ||
                data;

            if (comparisonResults) {

                comparisonResults.innerHTML = renderMarkdown(
                    typeof result === "string"
                        ? result
                        : JSON.stringify(result, null, 2)
                );

            }

            showStatus(
                comparisonStatus,
                "Document comparison completed.",
                "success"
            );

        } catch (error) {

            showStatus(
                comparisonStatus,
                error.message,
                "error"
            );

        } finally {

            isComparing = false;

            setLoading(compareDocumentsButton, false);

            updateComparisonButton();

        }

    });


    // =====================================================
    // 13. CHATBOT SOURCES
    // =====================================================

    function renderSources(sources) {

        if (!sourcesOutput) return;

        if (!Array.isArray(sources) || !sources.length) {

            sourcesOutput.innerHTML = "";

            return;

        }

        const sourceHTML = sources.map((source, index) => {

            const filename =
                source.filename || selectedDocument || "";

            const page = Math.max(
                1,
                Number(source.page || source.page_number || 1)
            );

            const extension =
                filename.split(".").pop().toLowerCase();

            let sourceLink = "";

            if (extension === "pdf") {

                sourceLink = `
                    <a
                        href="/view/${encodeURIComponent(filename)}#page=${page}"
                        target="_blank"
                        rel="noopener noreferrer"
                    >
                        <i class="fas fa-file-pdf"></i>
                        ${escapeHTML(filename)} · Page ${page}
                    </a>
                `;

            } else {

                sourceLink = `
                    <span class="source-reference">
                        <i class="fas fa-file-word"></i>
                        ${escapeHTML(filename)} · Page ${page}
                    </span>
                `;

            }

            const snippet =
                source.content ||
                source.chunk ||
                source.text ||
                "";

            return `

                <div class="source-item">

                    <div class="source-heading">
                        Source ${index + 1}
                    </div>

                    ${sourceLink}

                    ${snippet ? `
                        <p>${escapeHTML(snippet.slice(0, 450))}</p>
                    ` : ""}

                </div>

            `;

        }).join("");

        sourcesOutput.innerHTML = `

            <h4>
                <i class="fas fa-book-open"></i>
                Document Sources
            </h4>

            ${sourceHTML}

        `;

    }


    // =====================================================
    // 14. CHATBOT
    // =====================================================

    function updateChatButton() {

        if (!askButton) return;

        askButton.disabled =
            !selectedDocument ||
            !questionInput?.value.trim() ||
            isAsking;

    }


    chatForm?.addEventListener("submit", async event => {

        event.preventDefault();

        if (isAsking) return;

        if (!requireSelectedDocument()) return;

        const question = questionInput?.value.trim();

        if (!question) {

            showStatus(
                questionStatus,
                "Please enter your question.",
                "error"
            );

            return;

        }

        isAsking = true;

        updateChatButton();

        setLoading(
            askButton,
            true,
            "Sending..."
        );

        showStatus(
            questionStatus,
            "Searching your document and preparing an answer...",
            "info"
        );

        const emptyState =
            answerCard?.querySelector(".chatbot-empty-state");

        if (emptyState) {
            emptyState.hidden = true;
        }

        if (answerOutput) {
            answerOutput.innerHTML = "";
        }

        if (sourcesOutput) {
            sourcesOutput.innerHTML = "";
        }

        try {

            const data = await requestJSON(API.ask, {

                method: "POST",

                headers: {
                    "Content-Type": "application/json"
                },

                body: JSON.stringify({

                    question: question,
                    filename: selectedDocument

                })

            });

            const answer =
                data.answer ||
                data.response ||
                "No answer was returned.";

            if (answerOutput) {

                answerOutput.innerHTML =
                    renderMarkdown(answer);

            }

            renderSources(
                data.sources ||
                data.citations ||
                []
            );

            showStatus(
                questionStatus,
                "Answer generated successfully.",
                "success"
            );

            questionInput.value = "";

            updateChatButton();

            answerCard?.scrollTo({

                top: answerCard.scrollHeight,

                behavior: "smooth"

            });

        } catch (error) {

            showStatus(
                questionStatus,
                error.message,
                "error"
            );

            if (emptyState) {
                emptyState.hidden = false;
            }

        } finally {

            isAsking = false;

            setLoading(askButton, false);

            updateChatButton();

        }

    });


    // Suggested questions.

    document.querySelectorAll(".suggestion-chip").forEach(button => {

        button.addEventListener("click", () => {

            if (!questionInput) return;

            questionInput.value =
                button.dataset.question || "";

            questionInput.focus();

            updateChatButton();

        });

    });


    questionInput?.addEventListener("input", updateChatButton);


    // =====================================================
    // 15. REPORT GENERATION
    // =====================================================

    reportForm?.addEventListener("submit", async event => {

        event.preventDefault();

        if (isGeneratingReport) return;

        const filename = reportDocumentSelect?.value;
        const type = reportType?.value;
        const format = reportFormat?.value;

        if (!filename) {

            showStatus(
                reportStatus,
                "Please select a document.",
                "error"
            );

            return;

        }

        isGeneratingReport = true;

        updateReportButton();

        setLoading(
            generateReportButton,
            true,
            "Generating..."
        );

        showStatus(
            reportStatus,
            "Generating your report...",
            "info"
        );

        try {

            const data = await requestJSON(API.generateReport, {

                method: "POST",

                headers: {
                    "Content-Type": "application/json"
                },

                body: JSON.stringify({

                    filename: filename,
                    report_type: type,
                    report_format: format

                })

            });

            const downloadURL =
                data.download_url ||
                data.file_url ||
                data.url;

            if (downloadURL) {

                const link = document.createElement("a");

                link.href = downloadURL;

                link.download = "";

                document.body.appendChild(link);

                link.click();

                link.remove();

            }

            showStatus(
                reportStatus,
                data.message || "Report generated successfully.",
                "success"
            );

            await loadReportHistory();

        } catch (error) {

            showStatus(
                reportStatus,
                error.message,
                "error"
            );

        } finally {

            isGeneratingReport = false;

            setLoading(generateReportButton, false);

            updateReportButton();

        }

    });


    // =====================================================
    // 16. REPORT HISTORY
    // =====================================================

    async function loadReportHistory() {

        if (!reportHistory) return;

        try {

            const data = await requestJSON(API.reports);

            const reports = Array.isArray(data)
                ? data
                : data.reports || [];

            if (!reports.length) {

                reportHistory.innerHTML = `

                    <div class="result-placeholder">

                        <i class="fas fa-folder-open"></i>

                        <p>No reports generated yet.</p>

                    </div>

                `;

                return;

            }

            reportHistory.innerHTML = reports.map(report => {

                const title =
                    report.title ||
                    report.filename ||
                    report.report_type ||
                    "Legal Analysis Report";

                const date =
                    report.created_at ||
                    report.generated_at ||
                    "";

                const url =
                    report.download_url ||
                    report.file_url ||
                    report.url;

                const format =
                    (report.report_format || report.format || "")
                        .toLowerCase();

                const icon =
                    format === "docx"
                        ? "fa-file-word"
                        : "fa-file-pdf";

                return `

                    <div class="report-item">

                        <div class="report-item-icon">
                            <i class="fas ${icon}"></i>
                        </div>

                        <div class="report-item-details">

                            <strong>${escapeHTML(title)}</strong>

                            <span>${escapeHTML(formatDate(date))}</span>

                        </div>

                        ${url ? `

                            <a
                                href="${escapeHTML(url)}"
                                target="_blank"
                                rel="noopener noreferrer"
                            >
                                <i class="fas fa-download"></i>
                                Download
                            </a>

                        ` : ""}

                    </div>

                `;

            }).join("");

        } catch (error) {

            reportHistory.innerHTML = `

                <div class="result-placeholder">

                    <i class="fas fa-circle-exclamation"></i>

                    <p>${escapeHTML(error.message)}</p>

                </div>

            `;

        }

    }


    refreshReportsButton?.addEventListener(
        "click",
        loadReportHistory
    );


    // =====================================================
    // 17. INITIALIZATION
    // =====================================================

    updateSelectedDocumentUI();

    loadDocuments();

    loadReportHistory();

});
