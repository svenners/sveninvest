const API = {
    async getSummary() {
        const res = await fetch('/api/portfolio/summary');
        if (!res.ok) throw new Error('Failed to load portfolio summary');
        return res.json();
    },

    async getHoldings(broker = '', assetClass = '') {
        const params = new URLSearchParams();
        if (broker && broker !== 'all') params.append('broker', broker);
        if (assetClass && assetClass !== 'all') params.append('asset_class', assetClass);
        const res = await fetch(`/api/portfolio/holdings?${params.toString()}`);
        if (!res.ok) throw new Error('Failed to load holdings');
        return res.json();
    },

    async getCharts() {
        const res = await fetch('/api/portfolio/charts');
        if (!res.ok) throw new Error('Failed to load chart data');
        return res.json();
    },

    async getTransactions(broker = '', limit = 100, offset = 0) {
        const params = new URLSearchParams({ limit, offset });
        if (broker && broker !== 'all') params.append('broker', broker);
        const res = await fetch(`/api/transactions?${params.toString()}`);
        if (!res.ok) throw new Error('Failed to load transactions');
        return res.json();
    },

    async getIntegrationsStatus() {
        const res = await fetch('/api/integrations/status');
        if (!res.ok) throw new Error('Failed to load integration status');
        return res.json();
    },

    async testBitpanda(apiKey) {
        const res = await fetch('/api/integrations/bitpanda/test', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ api_key: apiKey })
        });
        return res.json();
    },

    async saveBitpanda(apiKey) {
        const res = await fetch('/api/integrations/bitpanda/save', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ api_key: apiKey })
        });
        return res.json();
    },

    async syncBitpanda() {
        const res = await fetch('/api/integrations/bitpanda/sync', { method: 'POST' });
        return res.json();
    },

    async uploadBitpandaCsv(file) {
        const formData = new FormData();
        formData.append('file', file);
        const res = await fetch('/api/integrations/bitpanda/upload-csv', {
            method: 'POST',
            body: formData
        });
        return res.json();
    },

    async testIbkr(token, queryId) {
        const res = await fetch('/api/integrations/ibkr/test', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ token, query_id: queryId })
        });
        return res.json();
    },

    async saveIbkr(token, queryId) {
        const res = await fetch('/api/integrations/ibkr/save', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ token, query_id: queryId })
        });
        return res.json();
    },

    async syncIbkr() {
        const res = await fetch('/api/integrations/ibkr/sync', { method: 'POST' });
        return res.json();
    },

    async uploadIbkrCsv(file) {
        const formData = new FormData();
        formData.append('file', file);
        const res = await fetch('/api/integrations/ibkr/upload-csv', {
            method: 'POST',
            body: formData
        });
        return res.json();
    },

    async syncAll() {
        const res = await fetch('/api/integrations/sync-all', { method: 'POST' });
        return res.json();
    },

    async addManualHolding(payload) {
        const res = await fetch('/api/portfolio/manual', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        return res.json();
    },

    async deleteHolding(id) {
        const res = await fetch(`/api/portfolio/holdings/${id}`, { method: 'DELETE' });
        return res.json();
    },

    async loadDemoData() {
        const res = await fetch('/api/settings/demo-data', { method: 'POST' });
        return res.json();
    },

    async clearAllData() {
        const res = await fetch('/api/settings/clear-data', { method: 'POST' });
        return res.json();
    },

    async getDividendsSummary() {
        const res = await fetch('/api/dividends/summary');
        if (!res.ok) throw new Error('Failed to load dividend summary');
        return res.json();
    },

    async refreshDividends() {
        const res = await fetch('/api/dividends/refresh', { method: 'POST' });
        if (!res.ok) throw new Error('Failed to refresh dividend metrics');
        return res.json();
    },

    async getBenchmarks(timeframe = '1M') {
        const res = await fetch(`/api/benchmarks?timeframe=${encodeURIComponent(timeframe)}`);
        if (!res.ok) throw new Error('Failed to load benchmark comparison');
        return res.json();
    },

    async getHistoricalNetWorth(timeframe = 'ALL') {
        const res = await fetch(`/api/history/net-worth?timeframe=${encodeURIComponent(timeframe)}`);
        if (!res.ok) throw new Error('Failed to load historical net worth');
        return res.json();
    },

    async getHistoricalReports() {
        const res = await fetch('/api/history/reports');
        if (!res.ok) throw new Error('Failed to load performance reports');
        return res.json();
    },

    async takeSnapshot() {
        const res = await fetch('/api/history/snapshot', { method: 'POST' });
        return res.json();
    },

    async getAutoSyncSettings() {
        const res = await fetch('/api/settings/auto-sync');
        if (!res.ok) throw new Error('Failed to load auto-sync status');
        return res.json();
    },

    async saveAutoSyncSettings(enabled, intervalHours) {
        const res = await fetch('/api/settings/auto-sync', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ enabled, interval_hours: intervalHours })
        });
        return res.json();
    },

    async triggerAutoSync() {
        const res = await fetch('/api/settings/auto-sync/trigger', { method: 'POST' });
        return res.json();
    }
};

