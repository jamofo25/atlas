import { useStore } from '../store/store';
import type { TemplateStatus } from '../store/types';

const STATUS_STYLES: Record<TemplateStatus['status'], { bg: string; text: string; label: string }> = {
  'not-reviewed': { bg: 'bg-amber-100', text: 'text-amber-700', label: 'Not reviewed' },
  reviewed: { bg: 'bg-green-100', text: 'text-green-700', label: 'Reviewed' },
  locked: { bg: 'bg-gray-100', text: 'text-gray-600', label: 'Locked' },
};

const LEGAL_TEMPLATES = ['template-sow-fixed.docx', 'template-sow-tm.docx', 'template-change-order.docx'];

export function TemplatesScreen() {
  const { templates, setTemplateStatus, brand } = useStore();

  const reviewerName = brand.short ? `${brand.short} Admin` : 'Admin';

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Template Review</h1>
        <p className="text-gray-500 mt-1">Review and lock templates before the team can generate documents from them.</p>
      </div>

      <div className="bg-amber-50 border border-amber-200 rounded-xl p-4 flex items-start gap-3">
        <svg className="w-5 h-5 text-amber-600 flex-shrink-0 mt-0.5" fill="none" viewBox="0 0 24 24" strokeWidth={2} stroke="currentColor">
          <path strokeLinecap="round" strokeLinejoin="round" d="M12 9v3.75m-9.303 3.376c-.866 1.5.217 3.374 1.948 3.374h14.71c1.73 0 2.813-1.874 1.948-3.374L13.949 3.378c-.866-1.5-3.032-1.5-3.898 0L2.697 16.126ZM12 15.75h.007v.008H12v-.008Z" />
        </svg>
        <div className="text-sm text-amber-800">
          <strong>Legal gate:</strong> SOW and Change Order templates must be marked "Reviewed" before Atlas will generate documents from them. Have your legal team review the commercial terms first.
        </div>
      </div>

      <div className="space-y-4">
        {templates.map((t) => {
          const style = STATUS_STYLES[t.status];
          const isLegal = LEGAL_TEMPLATES.includes(t.filename);
          return (
            <div key={t.id} className="bg-white rounded-xl border border-gray-200 p-4 sm:p-5">
              <div className="flex items-start gap-3 sm:gap-4">
                <div className="flex-shrink-0 hidden sm:block">
                  <svg className="w-10 h-10 text-gray-300" fill="none" viewBox="0 0 24 24" strokeWidth={1} stroke="currentColor">
                    <path strokeLinecap="round" strokeLinejoin="round" d="M19.5 14.25v-2.625a3.375 3.375 0 0 0-3.375-3.375h-1.5A1.125 1.125 0 0 1 13.5 7.125v-1.5a3.375 3.375 0 0 0-3.375-3.375H8.25m2.25 0H5.625c-.621 0-1.125.504-1.125 1.125v17.25c0 .621.504 1.125 1.125 1.125h12.75c.621 0 1.125-.504 1.125-1.125V11.25a9 9 0 0 0-9-9Z" />
                  </svg>
                </div>

                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2 flex-wrap">
                    <h3 className="text-sm font-semibold text-gray-900">{t.name}</h3>
                    {isLegal && (
                      <span className="text-xs bg-red-50 text-red-600 px-2 py-0.5 rounded-full font-medium">Legal</span>
                    )}
                    <span className={`inline-block px-3 py-1 rounded-full text-xs font-semibold ${style.bg} ${style.text} sm:hidden`}>
                      {style.label}
                    </span>
                  </div>
                  <p className="text-xs text-gray-400 font-mono truncate">{t.filename}</p>
                  {t.reviewer && t.reviewedAt && (
                    <p className="text-xs text-gray-400 mt-1">
                      Reviewed by {t.reviewer} on {new Date(t.reviewedAt).toLocaleDateString()}
                    </p>
                  )}
                </div>

                <span className={`hidden sm:inline-block px-3 py-1 rounded-full text-xs font-semibold ${style.bg} ${style.text}`}>
                  {style.label}
                </span>
              </div>

              <div className="flex gap-2 mt-3 sm:mt-0 sm:justify-end flex-shrink-0">
                {t.status === 'not-reviewed' && (
                  <button
                    onClick={() => setTemplateStatus(t.id, 'reviewed', reviewerName)}
                    className="px-3 py-1.5 bg-green-600 text-white rounded-lg text-xs font-medium hover:bg-green-700 transition-colors"
                  >
                    Mark reviewed
                  </button>
                )}
                {t.status === 'reviewed' && (
                  <>
                    <button
                      onClick={() => setTemplateStatus(t.id, 'locked', t.reviewer ?? reviewerName)}
                      className="px-3 py-1.5 bg-gray-600 text-white rounded-lg text-xs font-medium hover:bg-gray-700 transition-colors"
                    >
                      Lock
                    </button>
                    <button
                      onClick={() => setTemplateStatus(t.id, 'not-reviewed')}
                      className="px-3 py-1.5 bg-gray-100 text-gray-600 rounded-lg text-xs font-medium hover:bg-gray-200 transition-colors"
                    >
                      Reset
                    </button>
                  </>
                )}
                {t.status === 'locked' && (
                  <button
                    onClick={() => setTemplateStatus(t.id, 'reviewed', t.reviewer ?? reviewerName)}
                    className="px-3 py-1.5 bg-gray-100 text-gray-600 rounded-lg text-xs font-medium hover:bg-gray-200 transition-colors"
                  >
                    Unlock
                  </button>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
