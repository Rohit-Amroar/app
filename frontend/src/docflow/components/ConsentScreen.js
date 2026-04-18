import React, { useState, useEffect } from 'react';
import { ShieldCheck, ChevronRight, FileText } from 'lucide-react';

/**
 * ConsentScreen — E-Sign Disclosure / "Review and Continue"
 *
 * Shown ONCE per session (keyed by sessionKey) before the signing UI.
 * All roles (Signer, Approver, Reviewer) must accept to proceed.
 *
 * Props:
 *   open: boolean
 *   sessionKey: string    — unique key per signer (e.g., `${token}::${email}`)
 *   documentName: string
 *   onContinue: () => void
 *   recipientName?: string
 */
const STORAGE_PREFIX = 'docflow.consent.v1';

export const hasAcceptedConsent = (sessionKey) => {
  if (!sessionKey) return false;
  try {
    return sessionStorage.getItem(`${STORAGE_PREFIX}.${sessionKey}`) === '1';
  } catch {
    return false;
  }
};

export const setAcceptedConsent = (sessionKey) => {
  if (!sessionKey) return;
  try {
    sessionStorage.setItem(`${STORAGE_PREFIX}.${sessionKey}`, '1');
  } catch {
    /* noop */
  }
};

const ConsentScreen = ({ open, sessionKey, documentName, onContinue, recipientName }) => {
  const [agreed, setAgreed] = useState(false);
  const [language, setLanguage] = useState('en-US');
  const [showDisclosure, setShowDisclosure] = useState(false);

  useEffect(() => {
    if (!open) setAgreed(false);
  }, [open]);

  if (!open) return null;

  const handleContinue = () => {
    if (!agreed) return;
    setAcceptedConsent(sessionKey);
    onContinue?.();
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-gradient-to-br from-indigo-900 via-purple-900 to-slate-900 p-4 overflow-y-auto"
      data-testid="consent-screen"
    >
      <div className="bg-white rounded-2xl shadow-2xl w-full max-w-2xl my-8 overflow-hidden">
        {/* Header */}
        <div className="px-8 pt-8 pb-4 border-b border-gray-100">
          <div className="flex items-center gap-3 mb-3">
            <div className="flex h-11 w-11 items-center justify-center rounded-full bg-indigo-50">
              <ShieldCheck className="h-5 w-5 text-indigo-600" />
            </div>
            <div>
              <h2 className="text-xl font-semibold text-gray-900">Review and continue</h2>
              <p className="text-xs text-gray-500">Electronic Record &amp; Signature Disclosure</p>
            </div>
          </div>
        </div>

        {/* Body */}
        <div className="px-8 py-6 space-y-4 text-sm text-gray-700 leading-relaxed">
          <p>
            {recipientName ? <>Dear <strong>{recipientName}</strong>,<br /><br /></> : null}
            You have been requested to review{documentName ? <> and take action on <strong>{documentName}</strong></> : null}.
            On the next page please review the document, and if you agree to use electronic records and signatures, click <strong>Continue</strong> to proceed.
          </p>

          <p>
            Signing will not be complete until you have reviewed the document, filled all required fields,
            and confirmed your signature by clicking <strong>Finish</strong> in the top-right of the page.
          </p>

          <p>
            Once completed, you will receive a copy of the signed document by email.
          </p>

          <div className="pt-2">
            <button
              type="button"
              onClick={() => setShowDisclosure(!showDisclosure)}
              className="text-indigo-600 hover:text-indigo-700 text-xs font-medium underline"
              data-testid="consent-toggle-disclosure"
            >
              {showDisclosure ? 'Hide' : 'Read'} the Electronic Record and Signature Disclosure
            </button>
            {showDisclosure && (
              <div className="mt-3 p-4 bg-gray-50 border border-gray-200 rounded-lg text-xs text-gray-600 leading-relaxed max-h-48 overflow-y-auto" data-testid="consent-disclosure-text">
                <p className="mb-2 font-semibold text-gray-800">Electronic Record and Signature Disclosure</p>
                <p className="mb-2">
                  By checking the box below you agree that: (1) any electronic records we provide are the equivalent of paper records; (2) your electronic signature on any document is legally binding; (3) you are accessing these records on a device that can view PDFs; and (4) you can print or download a copy at any time.
                </p>
                <p className="mb-2">
                  You may withdraw your consent at any time before signing by closing this window. After you sign, the document becomes legally binding.
                </p>
                <p>
                  For support or to request paper copies, contact the sender of this document.
                </p>
              </div>
            )}
          </div>

          {/* Checkbox */}
          <label className="flex items-start gap-3 pt-4 cursor-pointer select-none" data-testid="consent-checkbox-label">
            <input
              type="checkbox"
              checked={agreed}
              onChange={(e) => setAgreed(e.target.checked)}
              className="mt-0.5 w-4 h-4 accent-indigo-600 cursor-pointer"
              data-testid="consent-checkbox"
            />
            <span className="text-sm text-gray-800">
              I agree to use electronic records and signatures.
              <span className="text-red-500 ml-0.5">*</span>
            </span>
          </label>
        </div>

        {/* Footer */}
        <div className="px-8 py-5 bg-gray-50 border-t border-gray-100 flex items-center justify-between gap-3 flex-wrap">
          <select
            value={language}
            onChange={(e) => setLanguage(e.target.value)}
            className="px-3 py-2 text-xs border border-gray-200 rounded-lg bg-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
            data-testid="consent-language-select"
            aria-label="Language"
          >
            <option value="en-US">English (US)</option>
            <option value="en-GB">English (UK)</option>
          </select>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => window.print()}
              className="inline-flex items-center gap-1.5 px-3 py-2 text-xs font-medium text-gray-700 bg-white border border-gray-200 rounded-lg hover:bg-gray-50 transition-colors"
              data-testid="consent-print-btn"
            >
              <FileText className="h-3.5 w-3.5" />
              Print
            </button>
            <button
              type="button"
              disabled={!agreed}
              onClick={handleContinue}
              className={`inline-flex items-center gap-1.5 px-5 py-2 text-sm font-semibold rounded-lg transition-all ${
                agreed
                  ? 'bg-indigo-600 text-white hover:bg-indigo-700 shadow-sm hover:shadow-md'
                  : 'bg-gray-200 text-gray-400 cursor-not-allowed'
              }`}
              data-testid="consent-continue-btn"
            >
              Continue
              <ChevronRight className="h-4 w-4" />
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};

export default ConsentScreen;
