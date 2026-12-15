
document.addEventListener("DOMContentLoaded", () => {
    "use strict";

    // ==========================================
    // 1. GET HTML ELEMENTS
    // ==========================================

    const $ = (id) => document.getElementById(id);

    const documentSelect = $("insightsDocumentSelect");
    const extractButton = $("extractInsightsButton");
    const loadButton = $("loadInsightsButton");
    const deleteButton = $("deleteInsightsButton");

    const statusElement = $("insightsStatus");
    const resultsContainer = $("insightsResults");
    const emptyState = $("insightsEmptyState");

    const extractionStatusBadge = $("extractionStatusBadge");
    const documentNameElement = $("insightsDocumentName");
    const documentIdElement = $("insightsDocumentId");

    const totalPagesElement = $("totalPages");
    const totalChunksElement = $("totalChunksProcessed");
    const totalBatchesElement = $("totalBatches");

    const partiesCountElement = $("partiesCount");
    const financialCountElement = $("financialCount");
    const deadlinesCountElement = $("deadlinesCount");
    const responsibilitiesCountElement = $("responsibilitiesCount");

    const outputElements = {
        parties: $("partiesOutput"),
        agreement_details: $("agreementOutput"),
        financial_information: $("financialOutput"),
        deadlines: $("deadlinesOutput"),
        responsibilities: $("responsibilitiesOutput"),
        termination_conditions: $("terminationOutput"),
        missing_or_unclear_information: $("missingInformationOutput"),
        processing_metadata: $("processingOutput")
    };

    let documents = [];
    let isProcessing = false;

    // ==========================================
    // 2. HTML ESCAPING
    // ==========================================

    function escapeHTML(value) {
        return String(value)
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#039;");
    }

    // ==========================================
    // 3. STATUS MESSAGE
    // ==========================================

    function showStatus(message, type = "info") {
        if (!statusElement) return;

        const allowedTypes = ["info", "success", "error", "warning"];
        const safeType = allowedTypes.includes(type) ? type : "info";

        statusElement.textContent = message;
        statusElement.className = `status-message status-${safeType}`;
        statusElement.hidden = false;
    }

    function clearStatus() {
        if (!statusElement) return;

        statusElement.textContent = "";
        statusElement.className = "status-message";
        statusElement.hidden = true;
    }

    // ==========================================
    // 4. API REQUEST HELPER
    // ==========================================

    async function requestJSON(url, options = {}) {
        const response = await fetch(url, {
            credentials: "same-origin",
            ...options,
            headers: {
                Accept: "application/json",
                ...(options.headers || {})
            }
        });

        const contentType = response.headers.get("content-type") || "";

        let data;

        if (contentType.includes("application/json")) {
            data = await response.json();
        } else {
            const message = await response.text();

            throw new Error(
                message || `Server error: ${response.status}`
            );
        }

        if (!response.ok || data.success === false) {
            throw new Error(
                data.detail ||
                data.message ||
                `Request failed with status ${response.status}.`
            );
        }

        return data;
    }

    // ==========================================
    // 5. BUTTON LOADING MANAGEMENT
    // ==========================================

    function setButtonLoading(button, loading, loadingText) {
        if (!button) return;

        if (loading) {
            if (!button.dataset.originalText) {
                button.dataset.originalText = button.innerHTML;
            }

            button.disabled = true;

            button.innerHTML = `
                <i class="fas fa-spinner fa-spin"></i>
                ${escapeHTML(loadingText)}
            `;
        } else {
            if (button.dataset.originalText) {
                button.innerHTML = button.dataset.originalText;
                delete button.dataset.originalText;
            }
        }
    }

    function updateButtonStates() {
        const hasSelection = Boolean(documentSelect?.value);

        if (extractButton) {
            extractButton.disabled = !hasSelection || isProcessing;
        }

        if (loadButton) {
            loadButton.disabled = !hasSelection || isProcessing;
        }

        if (deleteButton) {
            deleteButton.disabled = !hasSelection || isProcessing;
        }
    }

    // ==========================================
    // 6. LOAD DOCUMENTS
    // ==========================================

    async function loadDocuments() {
        if (!documentSelect) return;

        documentSelect.innerHTML = `
            <option value="">Loading documents...</option>
        `;

        try {
            const data = await requestJSON("/documents");

            documents = Array.isArray(data)
                ? data
                : (Array.isArray(data.documents) ? data.documents : []);

            documentSelect.innerHTML = `
                <option value="">Select a document</option>
            `;

            documents.forEach(document => {
                const filename = document.filename || document.stored_filename || document.original_filename;
                if (!filename) return;

                const option = window.document.createElement("option");

                option.value = filename;

                option.textContent =
                    document.original_filename ||
                    document.filename;

                option.dataset.documentId =
                    document.document_id || "";

                documentSelect.appendChild(option);
            });

            if (documents.length === 0) {
                documentSelect.innerHTML = '<option value="">No documents uploaded yet</option>';
                showStatus(
                    "No documents found. Upload a PDF or DOCX document from the Dashboard first.",
                    "info"
                );
                showEmptyState();
            } else {
                clearStatus();
            }

        } catch (error) {
            documentSelect.innerHTML = `
                <option value="">Unable to load documents</option>
            `;

            showStatus(
                "Unable to load documents. Please refresh the page or return to Dashboard. " + error.message,
                "error"
            );
            documents = [];
        }

        updateButtonStates();
    }

    // ==========================================
    // 7. GET SELECTED DOCUMENT
    // ==========================================

    function getSelectedFilename() {
        return documentSelect?.value || "";
    }

    function getSelectedDocument() {
        const filename = getSelectedFilename();

        return documents.find(
            document => document.filename === filename
        );
    }

    // ==========================================
    // 8. EMPTY STATE AND RESULTS
    // ==========================================

    function showEmptyState() {
        if (resultsContainer) {
            resultsContainer.hidden = true;
        }

        if (emptyState) {
            emptyState.hidden = false;
        }
    }

    function showResults() {
        if (resultsContainer) {
            resultsContainer.hidden = false;
        }

        if (emptyState) {
            emptyState.hidden = true;
        }
    }

    // ==========================================
    // 9. FORMAT EXTRACTED INFORMATION
    // ==========================================

    function formatValue(value) {
        if (
            value === null ||
            value === undefined ||
            value === ""
        ) {
            return `
                <p class="result-placeholder">
                    No information available.
                </p>
            `;
        }

        if (Array.isArray(value)) {
            if (value.length === 0) {
                return `
                    <p class="result-placeholder">
                        No information found.
                    </p>
                `;
            }

            return `
                <ul class="insight-data-list">
                    ${value.map(item => `
                        <li class="insight-data-item">
                            ${formatValue(item)}
                        </li>
                    `).join("")}
                </ul>
            `;
        }

        if (typeof value === "object") {
            const entries = Object.entries(value);

            if (entries.length === 0) {
                return `
                    <p class="result-placeholder">
                        No information available.
                    </p>
                `;
            }

            return `
                <div class="insight-data-list">

                    ${entries.map(([key, item]) => `
                        <div class="insight-data-item">

                            <strong>
                                ${escapeHTML(
                                    key.replace(/_/g, " ")
                                )}
                            </strong>

                            <div>
                                ${formatValue(item)}
                            </div>

                        </div>
                    `).join("")}

                </div>
            `;
        }

        return `<p>${escapeHTML(value)}</p>`;
    }

    // ==========================================
    // 10. COUNT EXTRACTED INFORMATION
    // ==========================================

    function getItemCount(value) {
        if (Array.isArray(value)) {
            return value.length;
        }

        if (value && typeof value === "object") {
            return Object.keys(value).length;
        }

        if (
            value !== null &&
            value !== undefined &&
            String(value).trim() !== ""
        ) {
            return 1;
        }

        return 0;
    }

    function updateCounts(insights) {
        if (partiesCountElement) {
            partiesCountElement.textContent =
                getItemCount(insights.parties);
        }

        if (financialCountElement) {
            financialCountElement.textContent =
                getItemCount(insights.financial_information);
        }

        if (deadlinesCountElement) {
            deadlinesCountElement.textContent =
                getItemCount(insights.deadlines);
        }

        if (responsibilitiesCountElement) {
            responsibilitiesCountElement.textContent =
                getItemCount(insights.responsibilities);
        }
    }

    // ==========================================
    // 11. DISPLAY INSIGHTS
    // ==========================================

    function displayInsights(data, filename) {
        const insights = data.insights || {};
        const metadata = insights.processing_metadata || {};

        showResults();

        const selectedDocument = getSelectedDocument();

        if (documentNameElement) {
            documentNameElement.textContent =
                selectedDocument?.original_filename ||
                filename ||
                "Uploaded document";
        }

        if (documentIdElement) {
            documentIdElement.textContent =
                data.document_id ||
                selectedDocument?.document_id ||
                "Not available";
        }

        if (totalPagesElement) {
            totalPagesElement.textContent =
                data.total_pages ??
                metadata.total_pages ??
                0;
        }

        if (totalChunksElement) {
            totalChunksElement.textContent =
                data.total_chunks_processed ??
                data.chunks_processed ??
                metadata.total_chunks ??
                0;
        }

        if (totalBatchesElement) {
            totalBatchesElement.textContent =
                data.total_batches ??
                metadata.total_batches ??
                0;
        }

        if (extractionStatusBadge) {
            const allowedStatuses = [
                "completed",
                "processing",
                "failed",
                "not_started"
            ];

            const status = allowedStatuses.includes(
                data.extraction_status
            )
                ? data.extraction_status
                : "completed";

            extractionStatusBadge.textContent =
                status.replace(/_/g, " ").toUpperCase();

            extractionStatusBadge.className =
                `panel-tag ${status}`;
        }

        // Display every extracted category.
        Object.entries(outputElements).forEach(([key, element]) => {
            if (!element) return;

            element.innerHTML = formatValue(insights[key]);
        });

        updateCounts(insights);
    }

    // ==========================================
    // 12. CLEAR DISPLAYED INSIGHTS
    // ==========================================

    function clearInsightsDisplay() {
        Object.values(outputElements).forEach(element => {
            if (element) {
                element.innerHTML = `
                    <p class="result-placeholder">
                        No information available.
                    </p>
                `;
            }
        });

        [
            totalPagesElement,
            totalChunksElement,
            totalBatchesElement,
            partiesCountElement,
            financialCountElement,
            deadlinesCountElement,
            responsibilitiesCountElement
        ].forEach(element => {
            if (element) {
                element.textContent = "0";
            }
        });

        if (documentNameElement) {
            documentNameElement.textContent = "Document name";
        }

        if (documentIdElement) {
            documentIdElement.textContent = "Document ID";
        }

        if (extractionStatusBadge) {
            extractionStatusBadge.textContent = "NOT STARTED";
            extractionStatusBadge.className = "panel-tag";
        }

        showEmptyState();
    }

    // ==========================================
    // 13. EXTRACT INSIGHTS
    // ==========================================

    async function extractInsights() {
        const filename = getSelectedFilename();

        if (!filename) {
            showStatus(
                "Please select a document first.",
                "error"
            );
            return;
        }

        if (isProcessing) return;

        isProcessing = true;
        updateButtonStates();

        setButtonLoading(
            extractButton,
            true,
            "Extracting..."
        );

        clearStatus();

        showStatus(
            "Extracting key information from your document. Please wait...",
            "info"
        );

        try {
            const encodedFilename = encodeURIComponent(filename);

            const data = await requestJSON(
                `/documents/${encodedFilename}/insights`,
                {
                    method: "POST"
                }
            );

            if (!data.insights) {
                throw new Error(
                    "The server did not return extracted insights."
                );
            }

            displayInsights(data, filename);

            showStatus(
                "Document insights extracted successfully.",
                "success"
            );

        } catch (error) {
            showStatus(
                "Extraction failed: " + error.message,
                "error"
            );

        } finally {
            isProcessing = false;

            setButtonLoading(extractButton, false);
            updateButtonStates();
        }
    }

    // ==========================================
    // 14. LOAD SAVED INSIGHTS
    // ==========================================

    async function loadSavedInsights() {
        const filename = getSelectedFilename();

        if (!filename) {
            showStatus(
                "Please select a document first.",
                "error"
            );
            return;
        }

        if (isProcessing) return;

        isProcessing = true;
        updateButtonStates();

        setButtonLoading(
            loadButton,
            true,
            "Loading..."
        );

        clearStatus();

        try {
            const encodedFilename = encodeURIComponent(filename);

            const data = await requestJSON(
                `/documents/${encodedFilename}/insights`
            );

            if (!data.exists || !data.insights) {
                clearInsightsDisplay();

                showStatus(
                    "No saved insights found. Click Extract Insights to begin.",
                    "info"
                );

                return;
            }

            displayInsights(data, filename);

            showStatus(
                "Saved insights loaded successfully.",
                "success"
            );

        } catch (error) {
            showStatus(
                "Unable to load insights: " + error.message,
                "error"
            );

        } finally {
            isProcessing = false;

            setButtonLoading(loadButton, false);
            updateButtonStates();
        }
    }

    // ==========================================
    // 15. DELETE SAVED INSIGHTS
    // ==========================================

    async function deleteInsights() {
        const filename = getSelectedFilename();

        if (!filename) {
            showStatus(
                "Please select a document first.",
                "error"
            );
            return;
        }

        if (isProcessing) return;

        const confirmed = window.confirm(
            "Are you sure you want to delete the saved insights for this document?"
        );

        if (!confirmed) return;

        isProcessing = true;
        updateButtonStates();

        setButtonLoading(
            deleteButton,
            true,
            "Deleting..."
        );

        clearStatus();

        try {
            const encodedFilename = encodeURIComponent(filename);

            await requestJSON(
                `/documents/${encodedFilename}/insights`,
                {
                    method: "DELETE"
                }
            );

            clearInsightsDisplay();

            showStatus(
                "Saved insights deleted successfully.",
                "success"
            );

        } catch (error) {
            showStatus(
                "Unable to delete insights: " + error.message,
                "error"
            );

        } finally {
            isProcessing = false;

            setButtonLoading(deleteButton, false);
            updateButtonStates();
        }
    }

    // ==========================================
    // 16. DOCUMENT SELECTION CHANGE
    // ==========================================

    if (documentSelect) {
        documentSelect.addEventListener("change", () => {
            clearStatus();
            clearInsightsDisplay();
            updateButtonStates();
        });
    }

    // ==========================================
    // 17. BUTTON EVENTS
    // ==========================================

    if (extractButton) {
        extractButton.addEventListener(
            "click",
            extractInsights
        );
    }

    if (loadButton) {
        loadButton.addEventListener(
            "click",
            loadSavedInsights
        );
    }

    if (deleteButton) {
        deleteButton.addEventListener(
            "click",
            deleteInsights
        );
    }

    // ==========================================
    // 18. INITIALIZE PAGE
    // ==========================================

    clearInsightsDisplay();
    updateButtonStates();
    loadDocuments();

});
