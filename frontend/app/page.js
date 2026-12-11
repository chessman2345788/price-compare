"use client";

import { useEffect, useState } from "react";
import ProductCard from "../components/ProductCard";

const API_URL = (process.env.NEXT_PUBLIC_API_URL || "").replace(/\/+$/, "");

function formatUnderstoodSummary(filters) {
  if (!filters) return "";
  const parts = [];
  if (filters.keyword) parts.push(filters.keyword);
  if (filters.max_price) parts.push(`under ₹${filters.max_price}`);
  if (filters.sort === "price_asc") parts.push("cheapest first");
  if (filters.sort === "price_desc") parts.push("highest price first");
  if (filters.in_stock_only) parts.push("in stock only");
  return parts.join(", ");
}

async function fetchWithRetry(url, shouldRetry) {
  const maxRetries = shouldRetry ? 3 : 0;
  for (let attempt = 0; attempt <= maxRetries; attempt++) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 15000);
    try {
      const res = await fetch(url, { signal: controller.signal });
      clearTimeout(timer);
      if (res.status >= 500 && attempt < maxRetries) {
        await new Promise((r) => setTimeout(r, 3000));
        continue;
      }
      return res;
    } catch (err) {
      clearTimeout(timer);
      if (attempt === maxRetries) {
        throw err.name === "AbortError"
          ? new Error("Request timed out while waking up the server.")
          : err;
      }
      await new Promise((r) => setTimeout(r, 3000));
    }
  }
}

export default function HomePage() {
  const [query, setQuery] = useState("");
  const [smartSearch, setSmartSearch] = useState(false);
  const [platform, setPlatform] = useState("");
  const [sort, setSort] = useState("");
  const [inStockOnly, setInStockOnly] = useState(false);

  const [products, setProducts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [adminKey, setAdminKey] = useState("");
  const [isInitialLoad, setIsInitialLoad] = useState(true);
  const [error, setError] = useState("");
  const [aiStatus, setAiStatus] = useState(null);

  async function fetchStandardProducts(searchText = query) {
    setLoading(true);
    setError("");
    setAiStatus(null);
    try {
      if (!API_URL) {
        throw new Error("NEXT_PUBLIC_API_URL is not configured.");
      }
      const params = new URLSearchParams();
      if (searchText.trim()) params.set("q", searchText.trim());
      if (platform) params.set("platform", platform);
      if (sort) params.set("sort", sort);
      if (inStockOnly) params.set("in_stock", "true");

      const res = await fetchWithRetry(
        `${API_URL}/api/products?${params.toString()}`,
        isInitialLoad
      );
      if (!res.ok) throw new Error(`Server returned ${res.status}`);
      const data = await res.json();
      setProducts(data.products || []);
    } catch (err) {
      setError(`Could not load products: ${err.message || "Please try again."}`);
      setProducts([]);
    } finally {
      setLoading(false);
      setIsInitialLoad(false);
    }
  }

  async function runSmartSearch(searchText) {
    setLoading(true);
    setError("");
    try {
      if (!API_URL) {
        throw new Error("NEXT_PUBLIC_API_URL is not configured.");
      }
      const res = await fetch(`${API_URL}/api/ai-search`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          query: searchText,
          platform: platform || null,
          in_stock: inStockOnly ? true : null,
        }),
      });
      if (!res.ok) throw new Error(`Server returned ${res.status}`);
      const data = await res.json();
      setProducts(data.products || []);
      setAiStatus({
        usedAi: data.used_ai,
        summary: formatUnderstoodSummary(data.filters),
        rawQuery: searchText,
      });
    } catch (err) {
      setError(err.message || "Smart search failed. Please try again.");
      setProducts([]);
    } finally {
      setLoading(false);
      setIsInitialLoad(false);
    }
  }

  function handleRetry() {
    const trimmed = query.trim();
    if (smartSearch && trimmed) {
      runSmartSearch(trimmed);
    } else {
      fetchStandardProducts(query);
    }
  }

  async function handleRefreshPrices() {
    setRefreshing(true);
    setError("");
    try {
      if (!API_URL) {
        throw new Error("NEXT_PUBLIC_API_URL is not configured.");
      }
      const headers = {};
      if (adminKey.trim()) {
        headers.Authorization = `Bearer ${adminKey.trim()}`;
      }
      const res = await fetch(`${API_URL}/api/refresh`, {
        method: "POST",
        headers,
      });
      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        throw new Error(body.detail || `Server returned ${res.status}`);
      }
      handleRetry();
    } catch (err) {
      setError(err.message || "Could not refresh prices. Please try again.");
    } finally {
      setRefreshing(false);
    }
  }

  // Re-fetch when dropdown/checkbox filters change
  useEffect(() => {
    if (smartSearch && query.trim()) {
      runSmartSearch(query.trim());
    } else {
      fetchStandardProducts(query);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [platform, sort, inStockOnly]);

  function handleSubmit(e) {
    e.preventDefault();
    const trimmed = query.trim();
    if (smartSearch && trimmed) {
      runSmartSearch(trimmed);
    } else {
      fetchStandardProducts(trimmed);
    }
  }

  function handleSmartToggle() {
    const next = !smartSearch;
    setSmartSearch(next);
    if (!next) {
      fetchStandardProducts(query);
    }
  }

  return (
    <main className="mx-auto max-w-6xl px-4 py-6 sm:px-6 sm:py-8">
      <header className="mb-6">
        <h1 className="text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">
          Quick-Commerce Price Compare
        </h1>
        <p className="mt-1 text-sm text-slate-600">
          Compare grocery prices across Blinkit, Zepto, and Instamart.
        </p>
      </header>

      <section className="mb-6 rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <form onSubmit={handleSubmit} className="flex flex-col gap-3 sm:flex-row">
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder={
              smartSearch
                ? 'Try "cheap cooking oil under 150" or "milk under 40"'
                : "Search groceries (e.g., milk, salt, oil)..."
            }
            className="flex-1 rounded-lg border border-slate-300 px-3.5 py-2 text-sm focus:border-emerald-600 focus:outline-none"
          />

          <button
            type="button"
            onClick={handleSmartToggle}
            className={`cursor-pointer rounded-lg border px-3.5 py-2 text-sm font-medium transition ${
              smartSearch
                ? "border-violet-600 bg-violet-50 text-violet-700 hover:bg-violet-100"
                : "border-slate-300 bg-white text-slate-700 hover:bg-slate-50"
            }`}
          >
            ✨ Smart search
          </button>

          <button
            type="submit"
            className="cursor-pointer rounded-lg bg-slate-900 px-5 py-2 text-sm font-semibold text-white transition hover:bg-slate-800"
          >
            Search
          </button>
        </form>

        <div className="mt-4 flex flex-wrap items-center gap-3 border-t border-slate-100 pt-3">
          <select
            value={platform}
            onChange={(e) => setPlatform(e.target.value)}
            aria-label="Filter by platform"
            className="min-w-35 flex-1 cursor-pointer rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm text-slate-700 transition hover:border-slate-400 sm:flex-none"
          >
            <option value="">All platforms</option>
            <option value="Blinkit">Blinkit</option>
            <option value="Zepto">Zepto</option>
            <option value="Instamart">Instamart</option>
          </select>

          <select
            value={sort}
            onChange={(e) => setSort(e.target.value)}
            aria-label="Sort by price"
            disabled={smartSearch && Boolean(aiStatus)}
            className="min-w-40 flex-1 cursor-pointer rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm text-slate-700 transition hover:border-slate-400 disabled:cursor-not-allowed disabled:opacity-50 sm:flex-none"
          >
            <option value="">Sort: Default</option>
            <option value="price_asc">Price: Low to High</option>
            <option value="price_desc">Price: High to Low</option>
          </select>

          <label className="flex cursor-pointer items-center gap-2 text-sm text-slate-700">
            <input
              type="checkbox"
              checked={inStockOnly}
              onChange={(e) => setInStockOnly(e.target.checked)}
              className="h-4 w-4 cursor-pointer rounded border-slate-300 accent-emerald-600"
            />
            In stock only
          </label>

          <div className="ml-auto flex items-center gap-2">
            <input
              type="password"
              value={adminKey}
              onChange={(e) => setAdminKey(e.target.value)}
              placeholder="Admin key"
              aria-label="Admin key for price refresh"
              className="w-28 rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs focus:border-emerald-600 focus:outline-none"
            />
            <button
              type="button"
              onClick={handleRefreshPrices}
              disabled={refreshing || loading}
              className="cursor-pointer rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 transition hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {refreshing ? "Refreshing..." : "Refresh prices"}
            </button>
          </div>
        </div>

        {aiStatus && (
          <div className="mt-3 rounded-lg border border-violet-200 bg-violet-50 px-3 py-2 text-sm text-violet-900">
            {aiStatus.usedAi ? (
              <span>
                <span className="font-semibold">Understood:</span>{" "}
                {aiStatus.summary || aiStatus.rawQuery}
              </span>
            ) : (
              <span>
                <span className="font-semibold">Keyword fallback:</span>{" "}
                {aiStatus.rawQuery}
              </span>
            )}
          </div>
        )}
      </section>

      {error && (
        <div className="mb-6 flex flex-col items-start justify-between gap-3 rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700 sm:flex-row sm:items-center">
          <span>{error}</span>
          <button
            type="button"
            onClick={handleRetry}
            className="cursor-pointer rounded-lg bg-rose-700 px-3.5 py-1.5 text-xs font-semibold text-white transition hover:bg-rose-800"
          >
            Retry
          </button>
        </div>
      )}

      {loading ? (
        <div>
          {isInitialLoad && (
            <p className="mb-4 text-center text-sm font-medium text-slate-600">
              Waking up the server, this can take up to a minute...
            </p>
          )}
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {[1, 2, 3].map((n) => (
              <div
                key={n}
                className="h-64 animate-pulse rounded-xl border border-slate-200 bg-white p-4"
              >
                <div className="mb-4 h-20 rounded-lg bg-slate-100" />
                <div className="mb-2 h-10 rounded bg-slate-100" />
                <div className="h-10 rounded bg-slate-100" />
              </div>
            ))}
          </div>
        </div>
      ) : !error && products.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center">
          <p className="text-base font-medium text-slate-700">No products found</p>
          <p className="mt-1 text-sm text-slate-500">
            Try clearing your filters or searching for another item like milk or salt.
          </p>
        </div>
      ) : (
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {products.map((product) => (
            <ProductCard key={product.id} product={product} />
          ))}
        </div>
      )}
    </main>
  );
}
