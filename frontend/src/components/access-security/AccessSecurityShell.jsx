/**
 * AccessSecurityShell — lightweight page chrome for the top-level
 * Access & Security pages (Permission Sets, Effective Access, etc.).
 *
 * Renders a breadcrumb-style header back to Setup plus a short tagline,
 * then the child content. Intentionally minimal — the page itself owns
 * its own toolbar/actions; this shell only frames it.
 *
 * Feb 2026 — created as part of the Salesforce-style IA reorg that
 * moved Permission Sets / Effective Access out of Security Center.
 */
import React from 'react';
import { useNavigate } from 'react-router-dom';
import { ArrowLeft, ShieldCheck } from 'lucide-react';

export default function AccessSecurityShell({ title, description, children }) {
  const navigate = useNavigate();
  return (
    <div className="min-h-screen bg-slate-50">
      <header className="border-b bg-white">
        <div className="mx-auto max-w-7xl px-6 py-4">
          <button
            onClick={() => navigate('/setup')}
            className="mb-2 flex items-center gap-2 text-sm text-slate-500 hover:text-slate-700"
            data-testid="back-to-setup-btn"
          >
            <ArrowLeft className="h-4 w-4" />
            Back to Setup
          </button>
          <div className="flex items-center gap-2">
            <ShieldCheck className="h-5 w-5 text-indigo-600" />
            <h1 className="text-xl font-semibold text-slate-900" data-testid="access-security-shell-title">
              {title}
            </h1>
          </div>
          {description && (
            <p className="mt-1 text-sm text-slate-500">{description}</p>
          )}
        </div>
      </header>
      <main className="mx-auto max-w-7xl">{children}</main>
    </div>
  );
}
