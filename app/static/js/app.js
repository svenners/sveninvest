let assetChartInstance = null;
let brokerChartInstance = null;
let topHoldingsChartInstance = null;
let benchmarkChartInstance = null;
let dividendMonthlyChartInstance = null;
let historyNetWorthChartInstance = null;
let currentBenchmarkTimeframe = '1M';
let currentHistoryTimeframe = 'ALL';
let currentHistoryMode = 'capital';
let currentHistoryData = null;

let allHoldings = [];
let allTransactions = [];

// Initialize on DOM loaded
document.addEventListener('DOMContentLoaded', () => {
    setupTabNavigation();
    setupHoldingsFilters();
    setupModals();
    setupIntegrations();
    setupSettings();
    setupBenchmarks();
    setupDividends();
    setupHistory();
    setupAutoSyncControls();
    refreshAllData();
});


// Format currency
function formatEUR(amount) {
    if (amount === undefined || amount === null || isNaN(amount)) return '€ 0.00';
    return new Intl.NumberFormat('de-DE', {
        style: 'currency',
        currency: 'EUR',
        minimumFractionDigits: 2,
        maximumFractionDigits: 2
    }).format(amount);
}

function formatPercent(pct) {
    if (pct === undefined || pct === null || isNaN(pct)) return '0.00%';
    const sign = pct > 0 ? '+' : '';
    return `${sign}${pct.toFixed(2)}%`;
}

// Show alert notifications
function showToast(message, type = 'info') {
    const toast = document.getElementById('toast');
    const toastMsg = document.getElementById('toast-message');
    const toastIcon = document.getElementById('toast-icon');
    
    if (!toast || !toastMsg) return;
    
    toastMsg.textContent = message;
    
    let borderClass = 'border-blue-500';
    let iconName = 'info';
    if (type === 'success') {
        borderClass = 'border-emerald-500';
        iconName = 'check-circle';
    } else if (type === 'error') {
        borderClass = 'border-rose-500';
        iconName = 'alert-triangle';
    }
    
    toast.className = `fixed bottom-6 right-6 z-50 flex items-center gap-3 px-4 py-3 rounded-xl bg-gray-900 text-white shadow-2xl border-l-4 ${borderClass} transition-all duration-300 transform translate-y-0 opacity-100`;
    
    setTimeout(() => {
        toast.className = 'fixed bottom-6 right-6 z-50 flex items-center gap-3 px-4 py-3 rounded-xl bg-gray-900 text-white shadow-2xl transition-all duration-300 transform translate-y-12 opacity-0 pointer-events-none';
    }, 4500);
}

// Tab navigation
function setupTabNavigation() {
    const tabs = document.querySelectorAll('.nav-tab');
    tabs.forEach(tab => {
        tab.addEventListener('click', () => {
            const targetId = tab.dataset.target;
            
            // Toggle active classes on tab buttons
            tabs.forEach(t => {
                t.classList.remove('bg-gray-800', 'text-white', 'shadow');
                t.classList.add('text-gray-400');
            });
            tab.classList.add('bg-gray-800', 'text-white', 'shadow');
            tab.classList.remove('text-gray-400');
            
            // Toggle tab views
            document.querySelectorAll('.tab-view').forEach(view => {
                view.classList.add('hidden');
            });
            const targetView = document.getElementById(targetId);
            if (targetView) targetView.classList.remove('hidden');

            if (targetId === 'view-overview') {
                renderCharts();
            } else if (targetId === 'view-holdings') {
                renderHoldingsTable();
            } else if (targetId === 'view-history') {
                loadHistoricalData();
                loadHistoryReports();
            } else if (targetId === 'view-benchmarks') {
                loadBenchmarks(currentBenchmarkTimeframe);
            } else if (targetId === 'view-dividends') {
                loadDividends();
            } else if (targetId === 'view-transactions') {
                loadTransactions();
            } else if (targetId === 'view-integrations') {
                loadIntegrationsStatus();
            } else if (targetId === 'view-settings') {
                loadAutoSyncStatus();
            }
        });
    });
}


// Refresh all portfolio data
async function refreshAllData() {
    const refreshBtn = document.getElementById('btn-sync-all');
    const refreshIcon = document.getElementById('icon-sync-all');
    if (refreshIcon) refreshIcon.classList.add('animate-spin-custom');
    
    try {
        const [summary, holdings, charts] = await Promise.all([
            API.getSummary(),
            API.getHoldings(),
            API.getCharts()
        ]);
        
        allHoldings = holdings;
        updateSummaryKPIs(summary);
        renderCharts(charts);
        renderHoldingsTable();
        loadIntegrationsStatus();
    } catch (err) {
        console.error('Data refresh error:', err);
    } finally {
        if (refreshIcon) refreshIcon.classList.remove('animate-spin-custom');
    }
}

// Update Top KPI cards
function updateSummaryKPIs(summary) {
    document.getElementById('kpi-net-worth').textContent = formatEUR(summary.total_net_worth_eur);
    
    const pnlVal = document.getElementById('kpi-unrealized-pnl');
    const pnlBadge = document.getElementById('kpi-pnl-badge');
    const isPositive = summary.total_unrealized_pnl_eur >= 0;
    
    pnlVal.textContent = formatEUR(summary.total_unrealized_pnl_eur);
    pnlVal.className = `text-lg font-bold font-mono ${isPositive ? 'text-emerald-400' : 'text-rose-400'}`;
    
    pnlBadge.textContent = formatPercent(summary.total_unrealized_pnl_percent);
    pnlBadge.className = `text-xs px-2 py-0.5 rounded-full font-semibold ${isPositive ? 'badge-emerald' : 'badge-rose'}`;
    
    document.getElementById('kpi-realized-pnl').textContent = formatEUR(summary.total_realized_pnl_eur);
    document.getElementById('kpi-bitpanda').textContent = formatEUR(summary.bitpanda_total_eur);
    document.getElementById('kpi-ibkr').textContent = formatEUR(summary.ibkr_total_eur);
    document.getElementById('kpi-cash').textContent = formatEUR(summary.cash_total_eur);

    // Update connection status indicators
    const bpBadge = document.getElementById('badge-bp-status');
    if (bpBadge) {
        bpBadge.className = summary.bitpanda_connected ? 'w-2.5 h-2.5 rounded-full bg-emerald-400 animate-pulse' : 'w-2.5 h-2.5 rounded-full bg-gray-500';
    }
    const ibkrBadge = document.getElementById('badge-ibkr-status');
    if (ibkrBadge) {
        ibkrBadge.className = summary.ibkr_connected ? 'w-2.5 h-2.5 rounded-full bg-emerald-400 animate-pulse' : 'w-2.5 h-2.5 rounded-full bg-gray-500';
    }
}

// Chart.js Visualizations
function renderCharts(chartData = null) {
    if (!chartData) {
        API.getCharts().then(data => renderCharts(data)).catch(console.error);
        return;
    }

    // 1. Asset Allocation Chart
    const ctxAsset = document.getElementById('chart-asset-allocation');
    if (ctxAsset) {
        if (assetChartInstance) assetChartInstance.destroy();
        assetChartInstance = new Chart(ctxAsset, {
            type: 'doughnut',
            data: {
                labels: chartData.asset_allocation.labels,
                datasets: [{
                    data: chartData.asset_allocation.values,
                    backgroundColor: [
                        '#F59E0B', // Amber / Crypto
                        '#3B82F6', // Blue / Stocks
                        '#EAB308', // Gold / Metals
                        '#10B981', // Emerald / Cash
                        '#6B7280'  // Gray / Other
                    ],
                    borderWidth: 2,
                    borderColor: '#141923',
                    hoverOffset: 4
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        position: 'bottom',
                        labels: { color: '#9CA3AF', font: { family: 'Plus Jakarta Sans', size: 12 }, padding: 16 }
                    },
                    tooltip: {
                        callbacks: {
                            label: function(ctx) {
                                return ` ${ctx.label}: ${formatEUR(ctx.raw)}`;
                            }
                        }
                    }
                },
                cutout: '72%'
            }
        });
    }

    // 2. Broker Allocation Chart
    const ctxBroker = document.getElementById('chart-broker-allocation');
    if (ctxBroker) {
        if (brokerChartInstance) brokerChartInstance.destroy();
        brokerChartInstance = new Chart(ctxBroker, {
            type: 'doughnut',
            data: {
                labels: chartData.broker_allocation.labels,
                datasets: [{
                    data: chartData.broker_allocation.values,
                    backgroundColor: [
                        '#06B6D4', // Cyan / Bitpanda
                        '#EF4444', // Red / IBKR
                        '#8B5CF6'  // Purple / Manual
                    ],
                    borderWidth: 2,
                    borderColor: '#141923',
                    hoverOffset: 4
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        position: 'bottom',
                        labels: { color: '#9CA3AF', font: { family: 'Plus Jakarta Sans', size: 12 }, padding: 16 }
                    },
                    tooltip: {
                        callbacks: {
                            label: function(ctx) {
                                return ` ${ctx.label}: ${formatEUR(ctx.raw)}`;
                            }
                        }
                    }
                },
                cutout: '72%'
            }
        });
    }

    // 3. Top Holdings Bar Chart
    const ctxTop = document.getElementById('chart-top-holdings');
    if (ctxTop) {
        if (topHoldingsChartInstance) topHoldingsChartInstance.destroy();
        topHoldingsChartInstance = new Chart(ctxTop, {
            type: 'bar',
            data: {
                labels: chartData.top_holdings.labels,
                datasets: [{
                    label: 'Value in EUR',
                    data: chartData.top_holdings.values,
                    backgroundColor: '#6366F1',
                    borderRadius: 6,
                    barPercentage: 0.6
                }]
            },
            options: {
                indexAxis: 'y',
                responsive: true,
                maintainAspectRatio: false,
                scales: {
                    x: {
                        grid: { color: '#1F2937' },
                        ticks: {
                            color: '#9CA3AF',
                            callback: val => '€ ' + (val >= 1000 ? (val / 1000).toFixed(0) + 'k' : val)
                        }
                    },
                    y: {
                        grid: { display: false },
                        ticks: { color: '#E5E7EB', font: { weight: '600' } }
                    }
                },
                plugins: {
                    legend: { display: false },
                    tooltip: {
                        callbacks: {
                            label: ctx => ` Value: ${formatEUR(ctx.raw)}`
                        }
                    }
                }
            }
        });
    }
}

// Holdings Filters and Table
function setupHoldingsFilters() {
    const searchInput = document.getElementById('search-holdings');
    const brokerSelect = document.getElementById('filter-broker');
    const categoryButtons = document.querySelectorAll('.cat-filter-btn');

    let currentCat = 'all';

    function applyFilters() {
        const query = searchInput.value.toLowerCase().trim();
        const selectedBroker = brokerSelect.value;

        const filtered = allHoldings.filter(h => {
            const matchQuery = h.symbol.toLowerCase().includes(query) || h.name.toLowerCase().includes(query);
            const matchBroker = selectedBroker === 'all' || h.broker === selectedBroker;
            const matchCat = currentCat === 'all' || h.asset_class === currentCat;
            return matchQuery && matchBroker && matchCat;
        });

        renderHoldingsRows(filtered);
    }

    if (searchInput) searchInput.addEventListener('input', applyFilters);
    if (brokerSelect) brokerSelect.addEventListener('change', applyFilters);

    categoryButtons.forEach(btn => {
        btn.addEventListener('click', () => {
            categoryButtons.forEach(b => {
                b.classList.remove('bg-indigo-600', 'text-white');
                b.classList.add('bg-gray-800', 'text-gray-400');
            });
            btn.classList.add('bg-indigo-600', 'text-white');
            btn.classList.remove('bg-gray-800', 'text-gray-400');
            currentCat = btn.dataset.cat;
            applyFilters();
        });
    });
}

function renderHoldingsTable() {
    renderHoldingsRows(allHoldings);
}

function renderHoldingsRows(items) {
    const tbody = document.getElementById('holdings-table-body');
    if (!tbody) return;

    if (!items || items.length === 0) {
        tbody.innerHTML = `
            <tr>
                <td colspan="9" class="text-center py-12 text-gray-500">
                    <div class="flex flex-col items-center justify-center gap-2">
                        <svg class="w-8 h-8 text-gray-600" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M20 13V6a2 2 0 00-2-2H6a2 2 0 00-2 2v7m16 0v5a2 2 0 01-2 2H6a2 2 0 01-2-2v-5m16 0h-2.586a1 1 0 00-.707.293l-2.414 2.414a1 1 0 01-.707.293h-3.172a1 1 0 01-.707-.293l-2.414-2.414A1 1 0 006.586 13H4"/></svg>
                        <span>No assets found matching the selected criteria.</span>
                    </div>
                </td>
            </tr>
        `;
        return;
    }

    tbody.innerHTML = items.map(h => {
        // Broker Badge
        let brokerBadge = `<span class="badge-indigo text-xs px-2.5 py-1 rounded-md font-medium">Manual</span>`;
        if (h.broker === 'bitpanda') {
            brokerBadge = `<span class="badge-blue text-xs px-2.5 py-1 rounded-md font-medium">Bitpanda</span>`;
        } else if (h.broker === 'ibkr') {
            brokerBadge = `<span class="badge-rose text-xs px-2.5 py-1 rounded-md font-medium">IBKR</span>`;
        }

        // Category Badge
        let catBadge = `<span class="text-xs px-2 py-0.5 rounded uppercase font-semibold text-gray-400 bg-gray-800">${h.asset_class}</span>`;
        if (h.asset_class === 'crypto') {
            catBadge = `<span class="badge-amber text-xs px-2 py-0.5 rounded font-semibold uppercase">Crypto</span>`;
        } else if (h.asset_class === 'etf') {
            catBadge = `<span class="badge-indigo text-xs px-2 py-0.5 rounded font-semibold uppercase">ETF</span>`;
        } else if (h.asset_class === 'commodity') {
            catBadge = `<span class="badge-amber text-xs px-2 py-0.5 rounded font-semibold uppercase">Metals</span>`;
        } else if (h.asset_class === 'cash') {
            catBadge = `<span class="badge-emerald text-xs px-2 py-0.5 rounded font-semibold uppercase">Cash</span>`;
        }

        // P&L styling
        const isPos = h.unrealized_pnl_eur >= 0;
        const pnlColor = isPos ? 'text-emerald-400' : 'text-rose-400';
        const pnlSign = isPos ? '+' : '';

        const deleteBtn = h.broker === 'manual' ? `
            <button onclick="deleteHoldingItem(${h.id})" class="text-gray-500 hover:text-rose-400 transition" title="Delete Asset">
                <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16"/></svg>
            </button>
        ` : '';

        return `
            <tr class="border-b border-gray-800/60 hover:bg-gray-800/30 transition text-sm">
                <td class="py-3.5 px-4">
                    <div class="flex items-center gap-3">
                        <div class="w-8 h-8 rounded-lg bg-gray-800 border border-gray-700 flex items-center justify-center font-bold text-xs text-indigo-400">
                            ${h.symbol.slice(0, 3)}
                        </div>
                        <div>
                            <div class="font-bold text-white flex items-center gap-2">
                                ${h.symbol}
                                ${catBadge}
                            </div>
                            <div class="text-xs text-gray-400 max-w-xs truncate">${h.name}</div>
                        </div>
                    </div>
                </td>
                <td class="py-3.5 px-4">${brokerBadge}</td>
                <td class="py-3.5 px-4 text-right font-mono font-medium text-gray-200">
                    ${h.quantity.toLocaleString('de-DE', { maximumFractionDigits: 6 })}
                </td>
                <td class="py-3.5 px-4 text-right font-mono text-gray-400">
                    ${formatEUR(h.cost_basis_eur / (h.quantity || 1))}
                </td>
                <td class="py-3.5 px-4 text-right font-mono font-medium text-gray-200">
                    ${formatEUR(h.current_price_eur)}
                </td>
                <td class="py-3.5 px-4 text-right font-mono font-bold text-white">
                    ${formatEUR(h.current_value_eur)}
                </td>
                <td class="py-3.5 px-4 text-right font-mono font-medium ${pnlColor}">
                    ${pnlSign}${formatEUR(h.unrealized_pnl_eur)}
                    <span class="text-xs block opacity-80">${pnlSign}${h.unrealized_pnl_percent.toFixed(2)}%</span>
                </td>
                <td class="py-3.5 px-4 text-right">
                    <div class="flex items-center justify-end gap-2">
                        <span class="font-mono text-xs text-gray-300 font-semibold">${h.portfolio_percentage.toFixed(1)}%</span>
                        <div class="w-12 bg-gray-800 rounded-full h-1.5 hidden sm:block">
                            <div class="bg-indigo-500 h-1.5 rounded-full" style="width: ${Math.min(h.portfolio_percentage, 100)}%"></div>
                        </div>
                    </div>
                </td>
                <td class="py-3.5 px-4 text-center">${deleteBtn}</td>
            </tr>
        `;
    }).join('');
}

async function deleteHoldingItem(id) {
    if (!confirm('Are you sure you want to remove this manual asset?')) return;
    try {
        await API.deleteHolding(id);
        showToast('Asset removed.', 'success');
        refreshAllData();
    } catch (err) {
        showToast(err.message, 'error');
    }
}

// Transactions Table
async function loadTransactions() {
    const tbody = document.getElementById('tx-table-body');
    if (!tbody) return;
    
    tbody.innerHTML = `<tr><td colspan="7" class="text-center py-8 text-gray-400">Loading transactions...</td></tr>`;
    
    try {
        const data = await API.getTransactions();
        allTransactions = data.items;
        
        if (!allTransactions || allTransactions.length === 0) {
            tbody.innerHTML = `<tr><td colspan="7" class="text-center py-8 text-gray-500">No transactions recorded yet.</td></tr>`;
            return;
        }

        tbody.innerHTML = allTransactions.map(tx => {
            const isBuy = tx.type === 'BUY';
            const typeBadge = isBuy
                ? `<span class="badge-emerald text-xs px-2.5 py-0.5 rounded font-bold uppercase">BUY</span>`
                : (tx.type === 'SELL'
                    ? `<span class="badge-rose text-xs px-2.5 py-0.5 rounded font-bold uppercase">SELL</span>`
                    : `<span class="badge-indigo text-xs px-2.5 py-0.5 rounded font-bold uppercase">${tx.type}</span>`);

            const dateFormatted = tx.timestamp ? tx.timestamp.replace('T', ' ').slice(0, 16) : '-';
            const brokerBadge = tx.broker === 'bitpanda'
                ? `<span class="text-xs text-blue-400 font-semibold">Bitpanda</span>`
                : `<span class="text-xs text-rose-400 font-semibold">IBKR</span>`;

            return `
                <tr class="border-b border-gray-800/60 hover:bg-gray-800/30 transition text-sm">
                    <td class="py-3.5 px-4 font-mono text-xs text-gray-400">${dateFormatted}</td>
                    <td class="py-3.5 px-4">${brokerBadge}</td>
                    <td class="py-3.5 px-4">${typeBadge}</td>
                    <td class="py-3.5 px-4 font-bold text-white">${tx.symbol}</td>
                    <td class="py-3.5 px-4 text-right font-mono">${tx.quantity.toLocaleString('de-DE', { maximumFractionDigits: 6 })}</td>
                    <td class="py-3.5 px-4 text-right font-mono text-gray-300">€ ${tx.price.toFixed(2)}</td>
                    <td class="py-3.5 px-4 text-right font-mono font-bold text-white">€ ${tx.total_amount.toFixed(2)}</td>
                </tr>
            `;
        }).join('');
    } catch (err) {
        tbody.innerHTML = `<tr><td colspan="7" class="text-center py-8 text-rose-400">Failed to load transactions: ${err.message}</td></tr>`;
    }
}

// Integrations Tab Logic
async function loadIntegrationsStatus() {
    try {
        const status = await API.getIntegrationsStatus();
        
        // Bitpanda Status Card
        const bpBadge = document.getElementById('status-badge-bitpanda');
        const bpLastSync = document.getElementById('bitpanda-last-sync');
        const bpKeyInput = document.getElementById('bp-api-key-input');
        
        if (status.bitpanda.configured) {
            bpBadge.textContent = 'Active / Connected';
            bpBadge.className = 'badge-emerald text-xs px-2.5 py-1 rounded-full font-semibold';
            if (bpKeyInput && !bpKeyInput.value) bpKeyInput.placeholder = status.bitpanda.masked_key;
        } else {
            bpBadge.textContent = 'Not Configured';
            bpBadge.className = 'badge-amber text-xs px-2.5 py-1 rounded-full font-semibold';
        }
        if (bpLastSync) bpLastSync.textContent = status.bitpanda.last_sync ? status.bitpanda.last_sync.replace('T', ' ').slice(0, 19) : 'Never';

        // IBKR Status Card
        const ibkrBadge = document.getElementById('status-badge-ibkr');
        const ibkrLastSync = document.getElementById('ibkr-last-sync');
        const ibkrTokenInput = document.getElementById('ibkr-token-input');
        const ibkrQueryInput = document.getElementById('ibkr-query-input');

        if (status.ibkr.configured) {
            ibkrBadge.textContent = 'Active / Connected';
            ibkrBadge.className = 'badge-emerald text-xs px-2.5 py-1 rounded-full font-semibold';
            if (ibkrTokenInput && !ibkrTokenInput.value) ibkrTokenInput.placeholder = status.ibkr.masked_token;
            if (ibkrQueryInput && !ibkrQueryInput.value) ibkrQueryInput.value = status.ibkr.query_id;
        } else {
            ibkrBadge.textContent = 'Not Configured';
            ibkrBadge.className = 'badge-amber text-xs px-2.5 py-1 rounded-full font-semibold';
        }
        if (ibkrLastSync) ibkrLastSync.textContent = status.ibkr.last_sync ? status.ibkr.last_sync.replace('T', ' ').slice(0, 19) : 'Never';

    } catch (err) {
        console.error('Integrations status error:', err);
    }
}

function setupIntegrations() {
    // 1. Bitpanda Actions
    document.getElementById('btn-test-bitpanda')?.addEventListener('click', async () => {
        const key = document.getElementById('bp-api-key-input').value.trim();
        if (!key) return showToast('Please enter a Bitpanda API Key to test.', 'error');
        showToast('Testing Bitpanda connection...', 'info');
        const res = await API.testBitpanda(key);
        showToast(res.message, res.success ? 'success' : 'error');
    });

    document.getElementById('btn-save-bitpanda')?.addEventListener('click', async () => {
        const key = document.getElementById('bp-api-key-input').value.trim();
        if (!key) return showToast('Please enter a Bitpanda API Key to save.', 'error');
        const res = await API.saveBitpanda(key);
        showToast(res.message, 'success');
        loadIntegrationsStatus();
    });

    document.getElementById('btn-sync-bitpanda')?.addEventListener('click', async () => {
        showToast('Syncing with Bitpanda API...', 'info');
        try {
            const res = await API.syncBitpanda();
            showToast(res.message, res.success ? 'success' : 'error');
            refreshAllData();
        } catch (err) {
            showToast(err.message, 'error');
        }
    });

    document.getElementById('bp-csv-input')?.addEventListener('change', async (e) => {
        const file = e.target.files[0];
        if (!file) return;
        showToast(`Uploading ${file.name}...`, 'info');
        try {
            const res = await API.uploadBitpandaCsv(file);
            showToast(res.message, res.success ? 'success' : 'error');
            refreshAllData();
        } catch (err) {
            showToast(err.message, 'error');
        }
    });

    // 2. IBKR Actions
    document.getElementById('btn-test-ibkr')?.addEventListener('click', async () => {
        const token = document.getElementById('ibkr-token-input').value.trim();
        const queryId = document.getElementById('ibkr-query-input').value.trim();
        if (!token || !queryId) return showToast('Please enter both IBKR Flex Token and Query ID.', 'error');
        showToast('Connecting to Interactive Brokers Flex Web Service...', 'info');
        const res = await API.testIbkr(token, queryId);
        showToast(res.message, res.success ? 'success' : 'error');
    });

    document.getElementById('btn-save-ibkr')?.addEventListener('click', async () => {
        const token = document.getElementById('ibkr-token-input').value.trim();
        const queryId = document.getElementById('ibkr-query-input').value.trim();
        if (!token || !queryId) return showToast('Please enter both Token and Query ID to save.', 'error');
        const res = await API.saveIbkr(token, queryId);
        showToast(res.message, 'success');
        loadIntegrationsStatus();
    });

    document.getElementById('btn-sync-ibkr')?.addEventListener('click', async () => {
        showToast('Requesting IBKR Flex Statement (may take 5-10s)...', 'info');
        try {
            const res = await API.syncIbkr();
            showToast(res.message, res.success ? 'success' : 'error');
            refreshAllData();
        } catch (err) {
            showToast(err.message, 'error');
        }
    });

    document.getElementById('ibkr-csv-input')?.addEventListener('change', async (e) => {
        const file = e.target.files[0];
        if (!file) return;
        showToast(`Uploading ${file.name}...`, 'info');
        try {
            const res = await API.uploadIbkrCsv(file);
            showToast(res.message, res.success ? 'success' : 'error');
            refreshAllData();
        } catch (err) {
            showToast(err.message, 'error');
        }
    });

    // 3. Global Sync All Button
    document.getElementById('btn-sync-all')?.addEventListener('click', async () => {
        showToast('Syncing all connected broker accounts...', 'info');
        try {
            await API.syncAll();
            showToast('All broker sync finished.', 'success');
            refreshAllData();
        } catch (err) {
            showToast(err.message, 'error');
        }
    });
}

// Modal handling
function setupModals() {
    const modal = document.getElementById('modal-manual-asset');
    const openBtn = document.getElementById('btn-open-manual-modal');
    const closeBtn = document.getElementById('btn-close-manual-modal');
    const form = document.getElementById('form-manual-asset');

    if (openBtn) openBtn.addEventListener('click', () => modal.classList.remove('hidden'));
    if (closeBtn) closeBtn.addEventListener('click', () => modal.classList.add('hidden'));

    if (form) {
        form.addEventListener('submit', async (e) => {
            e.preventDefault();
            const payload = {
                symbol: document.getElementById('manual-symbol').value.trim(),
                name: document.getElementById('manual-name').value.trim(),
                asset_class: document.getElementById('manual-class').value,
                quantity: parseFloat(document.getElementById('manual-qty').value),
                currency: document.getElementById('manual-currency').value,
                cost_basis: parseFloat(document.getElementById('manual-cost').value || 0),
                current_price: parseFloat(document.getElementById('manual-price').value || 0)
            };

            try {
                const res = await API.addManualHolding(payload);
                showToast(res.message, 'success');
                modal.classList.add('hidden');
                form.reset();
                refreshAllData();
            } catch (err) {
                showToast(err.message, 'error');
            }
        });
    }
}

// Settings & Demo Handlers
function setupSettings() {
    document.getElementById('btn-load-demo')?.addEventListener('click', async () => {
        if (!confirm('Load realistic demo portfolio (Bitcoin, Ethereum, VWCE, Apple, Gold, Cash)?')) return;
        try {
            const res = await API.loadDemoData();
            showToast(res.message, 'success');
            refreshAllData();
        } catch (err) {
            showToast(err.message, 'error');
        }
    });

    document.getElementById('btn-clear-all')?.addEventListener('click', async () => {
        if (!confirm('Are you sure you want to clear ALL portfolio holdings and transactions? This cannot be undone.')) return;
        try {
            const res = await API.clearAllData();
            showToast(res.message, 'info');
            refreshAllData();
        } catch (err) {
            showToast(err.message, 'error');
        }
    });
}

// ================= BENCHMARKS CONTROLLER =================

function setupBenchmarks() {
    const tfButtons = document.querySelectorAll('.benchmark-tf-btn');
    tfButtons.forEach(btn => {
        btn.addEventListener('click', () => {
            tfButtons.forEach(b => {
                b.classList.remove('bg-indigo-600', 'text-white');
                b.classList.add('text-gray-400');
            });
            btn.classList.add('bg-indigo-600', 'text-white');
            btn.classList.remove('text-gray-400');
            currentBenchmarkTimeframe = btn.dataset.tf;
            loadBenchmarks(currentBenchmarkTimeframe);
        });
    });
}

async function loadBenchmarks(timeframe = '1M') {
    try {
        const data = await API.getBenchmarks(timeframe);
        
        const portRet = data.summary.portfolio_return;
        const spyRet = data.summary.sp500_return;
        const msciRet = data.summary.msci_world_return;
        const btcRet = data.summary.bitcoin_return;
        const alphaSpy = data.summary.alpha_vs_sp500;
        const alphaMsci = data.summary.alpha_vs_msci_world;
        
        const kpiPort = document.getElementById('bench-kpi-portfolio');
        if (kpiPort) {
            kpiPort.textContent = formatPercent(portRet);
            kpiPort.className = `text-2xl font-bold font-mono ${portRet >= 0 ? 'text-indigo-400' : 'text-rose-400'}`;
        }
        
        const kpiSpy = document.getElementById('bench-kpi-sp500');
        if (kpiSpy) {
            kpiSpy.textContent = formatPercent(spyRet);
            kpiSpy.className = `text-2xl font-bold font-mono ${spyRet >= 0 ? 'text-blue-400' : 'text-rose-400'}`;
        }
        
        const kpiMsci = document.getElementById('bench-kpi-msci');
        if (kpiMsci) {
            kpiMsci.textContent = formatPercent(msciRet);
            kpiMsci.className = `text-2xl font-bold font-mono ${msciRet >= 0 ? 'text-emerald-400' : 'text-rose-400'}`;
        }
        
        const kpiBtc = document.getElementById('bench-kpi-btc');
        if (kpiBtc) {
            kpiBtc.textContent = formatPercent(btcRet);
            kpiBtc.className = `text-2xl font-bold font-mono ${btcRet >= 0 ? 'text-amber-400' : 'text-rose-400'}`;
        }
        
        const badgeSpy = document.getElementById('bench-alpha-sp500');
        if (badgeSpy) {
            badgeSpy.textContent = (alphaSpy >= 0 ? '+' : '') + alphaSpy.toFixed(1) + '% vs S&P';
            badgeSpy.className = alphaSpy >= 0 ? 'badge-emerald text-[10px] px-1.5 py-0.5 rounded font-mono' : 'badge-rose text-[10px] px-1.5 py-0.5 rounded font-mono';
        }
        
        const badgeMsci = document.getElementById('bench-alpha-msci');
        if (badgeMsci) {
            badgeMsci.textContent = (alphaMsci >= 0 ? '+' : '') + alphaMsci.toFixed(1) + '% vs MSCI';
            badgeMsci.className = alphaMsci >= 0 ? 'badge-emerald text-[10px] px-1.5 py-0.5 rounded font-mono' : 'badge-rose text-[10px] px-1.5 py-0.5 rounded font-mono';
        }

        // Render Chart.js Multi-Line
        const ctx = document.getElementById('chart-benchmark');
        if (!ctx) return;
        
        if (benchmarkChartInstance) benchmarkChartInstance.destroy();
        
        benchmarkChartInstance = new Chart(ctx, {
            type: 'line',
            data: {
                labels: data.labels,
                datasets: [
                    {
                        label: 'Your Portfolio',
                        data: data.datasets.portfolio.data,
                        borderColor: '#6366F1',
                        backgroundColor: 'rgba(99, 102, 241, 0.08)',
                        borderWidth: 3,
                        pointRadius: 0,
                        pointHoverRadius: 6,
                        fill: true,
                        tension: 0.35
                    },
                    {
                        label: 'S&P 500 (SPY)',
                        data: data.datasets.sp500.data,
                        borderColor: '#3B82F6',
                        borderWidth: 2,
                        pointRadius: 0,
                        pointHoverRadius: 5,
                        fill: false,
                        tension: 0.35
                    },
                    {
                        label: 'MSCI World (URTH)',
                        data: data.datasets.msci_world.data,
                        borderColor: '#10B981',
                        borderWidth: 2,
                        pointRadius: 0,
                        pointHoverRadius: 5,
                        fill: false,
                        tension: 0.35
                    },
                    {
                        label: 'Bitcoin (EUR)',
                        data: data.datasets.bitcoin.data,
                        borderColor: '#F59E0B',
                        borderWidth: 1.5,
                        borderDash: [4, 4],
                        pointRadius: 0,
                        pointHoverRadius: 5,
                        fill: false,
                        tension: 0.35
                    }
                ]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                interaction: {
                    mode: 'index',
                    intersect: false
                },
                scales: {
                    x: {
                        grid: { color: 'rgba(31, 41, 55, 0.6)' },
                        ticks: { color: '#9CA3AF', maxTicksLimit: 12 }
                    },
                    y: {
                        grid: { color: 'rgba(31, 41, 55, 0.6)' },
                        ticks: {
                            color: '#9CA3AF',
                            callback: val => (val > 0 ? '+' : '') + val.toFixed(1) + '%'
                        }
                    }
                },
                plugins: {
                    legend: { display: false },
                    tooltip: {
                        callbacks: {
                            label: ctx => ` ${ctx.dataset.label}: ${formatPercent(ctx.raw)}`
                        }
                    }
                }
            }
        });
    } catch (err) {
        console.error('Benchmark load error:', err);
    }
}

// ================= DIVIDENDS CONTROLLER =================

function setupDividends() {
    document.getElementById('btn-refresh-dividends')?.addEventListener('click', async () => {
        const icon = document.getElementById('icon-refresh-divs');
        if (icon) icon.classList.add('animate-spin-custom');
        showToast('Refreshing dividend rates & schedules from live market feeds...', 'info');
        try {
            const res = await API.refreshDividends();
            showToast(res.message, 'success');
            renderDividendViews(res.data);
        } catch (err) {
            showToast(err.message, 'error');
        } finally {
            if (icon) icon.classList.remove('animate-spin-custom');
        }
    });
}

async function loadDividends() {
    try {
        const data = await API.getDividendsSummary();
        renderDividendViews(data);
    } catch (err) {
        console.error('Dividends load error:', err);
    }
}

function renderDividendViews(data) {
    if (!data) return;
    
    const summary = data.summary;
    
    // 1. KPI Cards
    const kpiAnn = document.getElementById('div-kpi-annual');
    if (kpiAnn) kpiAnn.textContent = formatEUR(summary.total_annual_income_eur);
    
    const kpiMo = document.getElementById('div-kpi-monthly');
    if (kpiMo) kpiMo.textContent = formatEUR(summary.monthly_average_eur);
    
    const kpiYld = document.getElementById('div-kpi-yield');
    if (kpiYld) kpiYld.textContent = summary.portfolio_dividend_yield.toFixed(2) + '%';
    
    const kpiYoc = document.getElementById('div-kpi-yoc');
    if (kpiYoc) kpiYoc.textContent = summary.yield_on_cost.toFixed(2) + '%';

    // 2. 12-Month Projected Bar Chart
    const ctxMonthly = document.getElementById('chart-dividend-monthly');
    if (ctxMonthly) {
        if (dividendMonthlyChartInstance) dividendMonthlyChartInstance.destroy();
        dividendMonthlyChartInstance = new Chart(ctxMonthly, {
            type: 'bar',
            data: {
                labels: data.monthly_forecast.labels,
                datasets: [{
                    label: 'Expected Dividends (€)',
                    data: data.monthly_forecast.values,
                    backgroundColor: '#10B981',
                    borderRadius: 6,
                    barPercentage: 0.65
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: {
                    x: {
                        grid: { display: false },
                        ticks: { color: '#9CA3AF' }
                    },
                    y: {
                        grid: { color: 'rgba(31, 41, 55, 0.6)' },
                        ticks: {
                            color: '#9CA3AF',
                            callback: val => '€ ' + val.toFixed(0)
                        }
                    }
                },
                plugins: {
                    legend: { display: false },
                    tooltip: {
                        callbacks: {
                            label: ctx => ` Expected: ${formatEUR(ctx.raw)}`
                        }
                    }
                }
            }
        });
    }

    // 3. Upcoming Dividends List
    const upcomingList = document.getElementById('upcoming-dividends-list');
    if (upcomingList) {
        if (!data.upcoming_events || data.upcoming_events.length === 0) {
            upcomingList.innerHTML = `<div class="text-xs text-gray-500 py-6 text-center">No upcoming scheduled dividends.</div>`;
        } else {
            upcomingList.innerHTML = data.upcoming_events.map(ev => `
                <div class="flex items-center justify-between p-2.5 rounded-xl bg-gray-900/60 border border-gray-800/80 hover:border-gray-700/80 transition">
                    <div class="flex items-center gap-2.5">
                        <div class="w-7 h-7 rounded-lg bg-emerald-500/10 border border-emerald-500/20 flex items-center justify-center font-bold text-[10px] text-emerald-400">
                            ${ev.symbol.slice(0, 3)}
                        </div>
                        <div>
                            <div class="font-bold text-xs text-white">${ev.symbol}</div>
                            <div class="text-[10px] text-gray-400">${ev.pay_date}</div>
                        </div>
                    </div>
                    <div class="text-right">
                        <div class="font-mono font-bold text-xs text-emerald-400">+${formatEUR(ev.estimated_amount_eur)}</div>
                        <div class="text-[10px] text-gray-500">${ev.frequency}</div>
                    </div>
                </div>
            `).join('');
        }
    }

    // 4. Dividend Holdings Table
    const tbody = document.getElementById('dividend-holdings-table-body');
    if (tbody) {
        if (!data.holdings || data.holdings.length === 0) {
            tbody.innerHTML = `<tr><td colspan="8" class="text-center py-8 text-gray-500">No dividend-paying assets currently in portfolio.</td></tr>`;
        } else {
            tbody.innerHTML = data.holdings.map(h => {
                const brokerBadge = h.broker === 'bitpanda'
                    ? `<span class="badge-blue text-[11px] px-2 py-0.5 rounded font-medium">Bitpanda</span>`
                    : `<span class="badge-rose text-[11px] px-2 py-0.5 rounded font-medium">IBKR</span>`;

                return `
                    <tr class="border-b border-gray-800/60 hover:bg-gray-800/30 transition">
                        <td class="py-3 px-4">
                            <div class="font-bold text-white">${h.symbol}</div>
                            <div class="text-xs text-gray-400 truncate max-w-xs">${h.name}</div>
                        </td>
                        <td class="py-3 px-4">${brokerBadge}</td>
                        <td class="py-3 px-4 text-right font-mono font-medium">${h.quantity.toLocaleString('de-DE')}</td>
                        <td class="py-3 px-4 text-right font-mono text-gray-300">${formatEUR(h.annual_rate_eur)}</td>
                        <td class="py-3 px-4 text-right font-mono font-semibold text-emerald-400">${h.dividend_yield.toFixed(2)}%</td>
                        <td class="py-3 px-4 text-right font-mono font-bold text-white">${formatEUR(h.projected_annual_payout_eur)}</td>
                        <td class="py-3 px-4 text-center">
                            <span class="text-xs px-2 py-0.5 rounded font-mono bg-gray-800 text-gray-300">${h.frequency}</span>
                        </td>
                        <td class="py-3 px-4 text-right font-mono text-xs text-gray-400">${h.next_pay_date || '-'}</td>
                    </tr>
                `;
            }).join('');
        }
    }
}

// ==========================================
// HISTORICAL NET WORTH & PERFORMANCE REPORTS
// ==========================================

function setupHistory() {
    // 1. Timeframe filter buttons
    const tfButtons = document.querySelectorAll('.history-tf-btn');
    tfButtons.forEach(btn => {
        btn.addEventListener('click', () => {
            tfButtons.forEach(b => {
                b.classList.remove('bg-indigo-600', 'text-white', 'shadow');
                b.classList.add('text-gray-400');
            });
            btn.classList.add('bg-indigo-600', 'text-white', 'shadow');
            btn.classList.remove('text-gray-400');
            currentHistoryTimeframe = btn.dataset.tf;
            loadHistoricalData(currentHistoryTimeframe);
        });
    });

    // 2. Breakdown view mode buttons
    const modeBtns = {
        capital: document.getElementById('btn-mode-capital'),
        broker: document.getElementById('btn-mode-broker'),
        asset: document.getElementById('btn-mode-asset')
    };

    Object.entries(modeBtns).forEach(([mode, btn]) => {
        if (!btn) return;
        btn.addEventListener('click', () => {
            Object.values(modeBtns).forEach(b => {
                if (b) {
                    b.classList.remove('bg-indigo-600', 'text-white', 'font-semibold', 'shadow');
                    b.classList.add('text-gray-400');
                }
            });
            btn.classList.add('bg-indigo-600', 'text-white', 'font-semibold', 'shadow');
            btn.classList.remove('text-gray-400');
            currentHistoryMode = mode;
            if (currentHistoryData) {
                renderHistoryChart(currentHistoryData);
            }
        });
    });

    // 3. Take Snapshot button
    const snapBtn = document.getElementById('btn-take-snapshot');
    if (snapBtn) {
        snapBtn.addEventListener('click', async () => {
            try {
                snapBtn.disabled = true;
                snapBtn.classList.add('opacity-50');
                const res = await API.takeSnapshot();
                if (res.success) {
                    showToast('Portfolio snapshot recorded successfully!', 'success');
                    await loadHistoricalData(currentHistoryTimeframe);
                    await loadHistoryReports();
                } else {
                    showToast(res.message || 'Snapshot recording notice', 'info');
                }
            } catch (err) {
                showToast('Failed to record snapshot: ' + err.message, 'error');
            } finally {
                snapBtn.disabled = false;
                snapBtn.classList.remove('opacity-50');
            }
        });
    }
}

async function loadHistoricalData(timeframe = 'ALL') {
    try {
        const data = await API.getHistoricalNetWorth(timeframe);
        currentHistoryData = data;

        // Update KPIs
        const s = data.summary || {};
        const kpiStart = document.getElementById('hist-kpi-start');
        const kpiCurrent = document.getElementById('hist-kpi-current');
        const kpiChange = document.getElementById('hist-kpi-change');
        const kpiChangePct = document.getElementById('hist-kpi-change-pct');
        const kpiAth = document.getElementById('hist-kpi-ath');
        const kpiAthDate = document.getElementById('hist-kpi-ath-date');

        if (kpiStart) kpiStart.textContent = formatEUR(s.start_net_worth_eur);
        if (kpiCurrent) kpiCurrent.textContent = formatEUR(s.current_net_worth_eur);
        
        if (kpiChange) {
            const chg = s.change_eur || 0;
            const sign = chg >= 0 ? '+' : '';
            kpiChange.textContent = `${sign}${formatEUR(chg)}`;
            kpiChange.className = chg >= 0 ? 'text-2xl font-extrabold font-mono text-emerald-400 tracking-tight' : 'text-2xl font-extrabold font-mono text-rose-400 tracking-tight';
        }
        if (kpiChangePct) {
            const pct = s.change_percent || 0;
            kpiChangePct.textContent = formatPercent(pct);
            kpiChangePct.className = pct >= 0 ? 'text-[11px] text-emerald-400 font-semibold mt-1' : 'text-[11px] text-rose-400 font-semibold mt-1';
        }
        if (kpiAth) kpiAth.textContent = formatEUR(s.all_time_high_eur);
        if (kpiAthDate) kpiAthDate.textContent = s.all_time_high_date ? `Reached on ${s.all_time_high_date}` : 'All-time high';

        renderHistoryChart(data);
    } catch (err) {
        console.error('Failed to load historical net worth:', err);
    }
}

function renderHistoryChart(data) {
    const ctx = document.getElementById('chart-history-net-worth');
    if (!ctx) return;

    if (historyNetWorthChartInstance) {
        historyNetWorthChartInstance.destroy();
    }

    const labels = data.labels || [];
    const ds = data.datasets || {};
    let chartDatasets = [];

    if (currentHistoryMode === 'capital') {
        // Mode 1: Net Worth vs Invested Capital
        if (ds.net_worth) {
            chartDatasets.push({
                label: 'Total Net Worth',
                data: ds.net_worth.data,
                borderColor: '#3B82F6',
                backgroundColor: 'rgba(59, 130, 246, 0.12)',
                borderWidth: 3,
                fill: true,
                tension: 0.25,
                pointRadius: labels.length > 30 ? 0 : 3,
                pointHoverRadius: 6
            });
        }
        if (ds.cost_basis) {
            chartDatasets.push({
                label: 'Invested Capital (Cost Basis)',
                data: ds.cost_basis.data,
                borderColor: '#94A3B8',
                borderDash: [5, 5],
                borderWidth: 2,
                fill: false,
                tension: 0.2,
                pointRadius: 0
            });
        }
    } else if (currentHistoryMode === 'broker') {
        // Mode 2: By Broker (Bitpanda vs IBKR)
        if (ds.bitpanda) {
            chartDatasets.push({
                label: 'Bitpanda',
                data: ds.bitpanda.data,
                borderColor: '#059669',
                backgroundColor: 'rgba(5, 150, 105, 0.1)',
                borderWidth: 2.5,
                fill: true,
                tension: 0.25,
                pointRadius: labels.length > 30 ? 0 : 3
            });
        }
        if (ds.ibkr) {
            chartDatasets.push({
                label: 'Interactive Brokers',
                data: ds.ibkr.data,
                borderColor: '#DC2626',
                backgroundColor: 'rgba(220, 38, 38, 0.1)',
                borderWidth: 2.5,
                fill: true,
                tension: 0.25,
                pointRadius: labels.length > 30 ? 0 : 3
            });
        }
    } else if (currentHistoryMode === 'asset') {
        // Mode 3: By Asset Class
        if (ds.stocks) {
            chartDatasets.push({
                label: 'Stocks & ETFs',
                data: ds.stocks.data,
                borderColor: '#6366F1',
                backgroundColor: 'rgba(99, 102, 241, 0.1)',
                borderWidth: 2.5,
                fill: true,
                tension: 0.25,
                pointRadius: labels.length > 30 ? 0 : 3
            });
        }
        if (ds.crypto) {
            chartDatasets.push({
                label: 'Crypto',
                data: ds.crypto.data,
                borderColor: '#F59E0B',
                borderWidth: 2,
                fill: false,
                tension: 0.25,
                pointRadius: labels.length > 30 ? 0 : 3
            });
        }
        if (ds.cash) {
            chartDatasets.push({
                label: 'Cash',
                data: ds.cash.data,
                borderColor: '#14B8A6',
                borderWidth: 2,
                fill: false,
                tension: 0.25,
                pointRadius: labels.length > 30 ? 0 : 3
            });
        }
    }

    historyNetWorthChartInstance = new Chart(ctx, {
        type: 'line',
        data: {
            labels: labels,
            datasets: chartDatasets
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            interaction: {
                mode: 'index',
                intersect: false
            },
            plugins: {
                legend: {
                    position: 'top',
                    labels: {
                        color: '#9CA3AF',
                        font: { size: 12, weight: '600' },
                        usePointStyle: true,
                        boxWidth: 8
                    }
                },
                tooltip: {
                    backgroundColor: '#111827',
                    titleColor: '#F9FAFB',
                    bodyColor: '#E5E7EB',
                    borderColor: '#374151',
                    borderWidth: 1,
                    padding: 12,
                    callbacks: {
                        label: function(context) {
                            let label = context.dataset.label || '';
                            if (label) label += ': ';
                            if (context.parsed.y !== null) {
                                label += formatEUR(context.parsed.y);
                            }
                            return label;
                        }
                    }
                }
            },
            scales: {
                x: {
                    grid: { color: 'rgba(55, 65, 81, 0.3)' },
                    ticks: { color: '#9CA3AF', maxTicksLimit: 10 }
                },
                y: {
                    grid: { color: 'rgba(55, 65, 81, 0.3)' },
                    ticks: {
                        color: '#9CA3AF',
                        callback: function(val) {
                            return '€' + (val >= 1000 ? (val / 1000).toFixed(1) + 'k' : val);
                        }
                    }
                }
            }
        }
    });
}

async function loadHistoryReports() {
    try {
        const data = await API.getHistoricalReports();
        
        // 1. Monthly Performance Table
        const mBody = document.getElementById('monthly-report-table-body');
        if (mBody) {
            if (!data.monthly || data.monthly.length === 0) {
                mBody.innerHTML = `<tr><td colspan="7" class="text-center py-8 text-gray-500">No monthly snapshots recorded yet.</td></tr>`;
            } else {
                mBody.innerHTML = data.monthly.map(m => {
                    const gainClass = m.net_capital_gain_eur >= 0 ? 'text-emerald-400' : 'text-rose-400';
                    const retClass = m.return_percent >= 0 ? 'text-emerald-400' : 'text-rose-400';
                    const gainSign = m.net_capital_gain_eur >= 0 ? '+' : '';
                    const retSign = m.return_percent >= 0 ? '+' : '';

                    return `
                        <tr class="border-b border-gray-800/60 hover:bg-gray-800/30 transition">
                            <td class="py-3 px-4 font-bold text-white">${m.period}</td>
                            <td class="py-3 px-4 text-right text-gray-300">${formatEUR(m.starting_value_eur)}</td>
                            <td class="py-3 px-4 text-right text-indigo-400">${m.inflows_eur > 0 ? '+' + formatEUR(m.inflows_eur) : '€ 0.00'}</td>
                            <td class="py-3 px-4 text-right text-gray-400">${m.outflows_eur > 0 ? '-' + formatEUR(m.outflows_eur) : '€ 0.00'}</td>
                            <td class="py-3 px-4 text-right font-bold text-white">${formatEUR(m.ending_value_eur)}</td>
                            <td class="py-3 px-4 text-right font-bold ${gainClass}">${gainSign}${formatEUR(m.net_capital_gain_eur)}</td>
                            <td class="py-3 px-4 text-right font-bold ${retClass}">${retSign}${m.return_percent.toFixed(2)}%</td>
                        </tr>
                    `;
                }).join('');
            }
        }

        // 2. Annual Summary Table
        const aBody = document.getElementById('annual-report-table-body');
        if (aBody) {
            if (!data.annual || data.annual.length === 0) {
                aBody.innerHTML = `<tr><td colspan="6" class="text-center py-8 text-gray-500">No annual statements available yet.</td></tr>`;
            } else {
                aBody.innerHTML = data.annual.map(a => {
                    const gainClass = a.total_gain_eur >= 0 ? 'text-emerald-400' : 'text-rose-400';
                    const retClass = a.return_percent >= 0 ? 'text-emerald-400' : 'text-rose-400';
                    const gainSign = a.total_gain_eur >= 0 ? '+' : '';
                    const retSign = a.return_percent >= 0 ? '+' : '';

                    return `
                        <tr class="border-b border-gray-800/60 hover:bg-gray-800/30 transition">
                            <td class="py-3 px-4 font-bold text-white">${a.year}</td>
                            <td class="py-3 px-4 text-right text-gray-300">${formatEUR(a.starting_value_eur)}</td>
                            <td class="py-3 px-4 text-right font-bold text-white">${formatEUR(a.ending_value_eur)}</td>
                            <td class="py-3 px-4 text-right text-indigo-400">${formatEUR(a.net_contributions_eur)}</td>
                            <td class="py-3 px-4 text-right font-bold ${gainClass}">${gainSign}${formatEUR(a.total_gain_eur)}</td>
                            <td class="py-3 px-4 text-right font-bold ${retClass}">${retSign}${a.return_percent.toFixed(2)}%</td>
                        </tr>
                    `;
                }).join('');
            }
        }
    } catch (err) {
        console.error('Failed to load performance reports:', err);
    }
}

// ==========================================
// SCHEDULED AUTO-SYNC CONTROLS
// ==========================================

function setupAutoSyncControls() {
    const saveBtn = document.getElementById('btn-save-autosync');
    const triggerBtn = document.getElementById('btn-trigger-autosync');
    const toggle = document.getElementById('autosync-enabled-toggle');
    const select = document.getElementById('autosync-interval-select');

    if (saveBtn) {
        saveBtn.addEventListener('click', async () => {
            const enabled = toggle ? toggle.checked : true;
            const interval = select ? parseInt(select.value, 10) : 6;
            try {
                saveBtn.disabled = true;
                const res = await API.saveAutoSyncSettings(enabled, interval);
                showToast(res.message, 'success');
                loadAutoSyncStatus();
            } catch (err) {
                showToast('Failed to save auto-sync settings: ' + err.message, 'error');
            } finally {
                saveBtn.disabled = false;
            }
        });
    }

    if (triggerBtn) {
        triggerBtn.addEventListener('click', async () => {
            try {
                triggerBtn.disabled = true;
                triggerBtn.classList.add('opacity-50');
                showToast('Starting full portfolio sync & snapshot...', 'info');
                const res = await API.triggerAutoSync();
                if (res.success) {
                    showToast('Sync & snapshot finished: ' + res.message, 'success');
                    await refreshAllData();
                    await loadHistoricalData(currentHistoryTimeframe);
                    await loadHistoryReports();
                    loadAutoSyncStatus();
                } else {
                    showToast('Sync completed with notice: ' + (res.error || res.message), 'info');
                }
            } catch (err) {
                showToast('Auto-sync trigger error: ' + err.message, 'error');
            } finally {
                triggerBtn.disabled = false;
                triggerBtn.classList.remove('opacity-50');
            }
        });
    }
}

async function loadAutoSyncStatus() {
    try {
        const data = await API.getAutoSyncSettings();
        const toggle = document.getElementById('autosync-enabled-toggle');
        const select = document.getElementById('autosync-interval-select');
        const badge = document.getElementById('autosync-status-badge');
        const lastTime = document.getElementById('autosync-last-time');
        const nextTime = document.getElementById('autosync-next-time');
        const detailsText = document.getElementById('autosync-details-text');

        if (toggle) toggle.checked = data.enabled;
        if (select) select.value = data.interval_hours.toString();

        if (badge) {
            if (data.enabled) {
                badge.className = 'badge-emerald text-xs px-2.5 py-1 rounded-full font-semibold';
                badge.textContent = 'Active';
            } else {
                badge.className = 'badge-rose text-xs px-2.5 py-1 rounded-full font-semibold';
                badge.textContent = 'Disabled';
            }
        }

        if (lastTime) {
            lastTime.textContent = data.last_sync ? new Date(data.last_sync).toLocaleString() : 'Never';
        }
        if (nextTime) {
            nextTime.textContent = data.next_sync || 'Not scheduled';
        }
        if (detailsText) {
            detailsText.textContent = data.details || data.error || 'Auto-sync background daemon active.';
        }
    } catch (err) {
        console.error('Failed to load auto-sync status:', err);
    }
}

