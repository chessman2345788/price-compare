"use client";

import { useEffect, useState } from "react";

function formatUpdatedAgo(isoString) {
  const diffMs = Date.now() - new Date(isoString).getTime();
  const minutes = Math.max(1, Math.floor(diffMs / 60000));
  if (minutes < 60) return `Updated ${minutes} min ago`;
  const hours = Math.floor(minutes / 60);
  return `Updated ${hours}h ago`;
}

export default function ProductCard({ product }) {
  const [imgError, setImgError] = useState(false);

  useEffect(() => {
    setImgError(false);
  }, [product.image_url]);

  const firstLetter = product.name ? product.name.charAt(0).toUpperCase() : "?";

  return (
    <div className="flex flex-col overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm transition hover:shadow-md">
      <div className="flex items-center gap-4 border-b border-slate-100 p-4">
        {!product.image_url || imgError ? (
          <div
            aria-label={product.name}
            className="flex h-32 w-32 shrink-0 items-center justify-center rounded-lg border border-slate-200 bg-slate-100 text-3xl font-bold text-slate-500"
          >
            {firstLetter}
          </div>
        ) : (
          <img
            src={product.image_url}
            alt={product.name}
            onError={() => setImgError(true)}
            className="h-32 w-32 shrink-0 rounded-lg border border-slate-100 bg-white object-contain p-1"
          />
        )}

        <div className="min-w-0 flex-1">
          <h2 className="text-lg font-semibold leading-snug text-slate-900">
            {product.name}
          </h2>
          {product.lowest_price !== null ? (
            <div>
              <p className="mt-1 text-sm text-emerald-700">
                Best: <span className="font-semibold">₹{product.lowest_price}</span> on{" "}
                <span className="font-medium">{product.best_platform}</span>
              </p>
              {product.savings > 0 && (
                <p className="text-xs font-medium text-emerald-600">
                  Save ₹{product.savings} compared to the highest price
                </p>
              )}
            </div>
          ) : (
            <p className="mt-1 text-sm text-rose-600">Currently out of stock</p>
          )}
        </div>
      </div>

      <div className="divide-y divide-slate-100">
        {product.prices.map((row) => {
          const isBest =
            row.in_stock &&
            product.lowest_price !== null &&
            row.price === product.lowest_price;
          const isFastest =
            row.in_stock &&
            product.fastest_minutes !== null &&
            row.delivery_minutes === product.fastest_minutes;

          return (
            <div
              key={row.platform}
              className={`flex cursor-pointer items-center justify-between gap-3 px-4 py-3 transition-colors ${
                isBest
                  ? "bg-emerald-50/80 hover:bg-emerald-100/80"
                  : "bg-white hover:bg-slate-50"
              }`}
            >
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-1.5">
                  <span className="rounded bg-slate-100 px-2 py-0.5 text-xs font-semibold text-slate-800">
                    {row.platform}
                  </span>
                  {isBest && (
                    <span className="rounded-full bg-emerald-600 px-2 py-0.5 text-xs font-semibold text-white">
                      Best price
                    </span>
                  )}
                  {isFastest && (
                    <span className="rounded-full bg-sky-100 px-2 py-0.5 text-xs font-semibold text-sky-800">
                      Fastest
                    </span>
                  )}
                  {!row.in_stock && (
                    <span className="rounded-full bg-slate-200 px-2 py-0.5 text-xs font-medium text-slate-600">
                      Out of stock
                    </span>
                  )}
                </div>
                <p className="mt-1 text-xs text-slate-600">
                  Delivery in {row.delivery_minutes} min ·{" "}
                  {row.delivery_fee > 0 ? `₹${row.delivery_fee} fee` : "Free delivery"}
                </p>
                <p className="text-xs text-slate-400">
                  {formatUpdatedAgo(row.last_updated)}
                </p>
              </div>

              <div className="text-right">
                <div className="flex items-baseline justify-end gap-1.5">
                  <span
                    className={`text-base font-bold ${
                      row.in_stock ? "text-slate-900" : "text-slate-400"
                    }`}
                  >
                    ₹{row.price}
                  </span>
                  {row.mrp > row.price && (
                    <span className="text-xs text-slate-400 line-through">
                      ₹{row.mrp}
                    </span>
                  )}
                </div>
                {row.discount_percent > 0 && (
                  <p className="text-xs font-medium text-emerald-700">
                    {row.discount_percent}% off
                  </p>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
