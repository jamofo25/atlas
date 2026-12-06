import JSZip from 'jszip';
import { saveAs } from 'file-saver';
import { useStore } from '../store/store';

export function ExportScreen() {
  const { brand, team, templates, getExportData } = useStore();

  const brandReady = brand.company && brand.short && brand.prefix.length >= 2;
  const teamReady = team.length > 0;
  const legalTemplates = templates.filter((t) => ['template-sow-fixed.docx', 'template-sow-tm.docx', 'template-change-order.docx'].includes(t.filename));
  const legalReviewed = legalTemplates.every((t) => t.status !== 'not-reviewed');

  const checks = [
    { label: 'Brand identity configured', ok: brandReady, screen: 'brand' as const },
    { label: 'At least one team member', ok: teamReady, screen: 'team' as const },
    { label: 'Legal templates reviewed', ok: legalReviewed, screen: 'templates' as const },
  ];

  const allReady = checks.every((c) => c.ok);

  const handleExport = async () => {
    const zip = new JSZip();
    const folder = zip.folder('atlas-bundle')!;

    folder.file('atlas-config.json', JSON.stringify(getExportData(), null, 2));

    if (brand.logo) {
      const response = await fetch(brand.logo);
      const blob = await response.blob();
      const assets = folder.folder('assets')!;
      assets.file('logo.png', blob);
      assets.file('logo-pptx.png', blob);
      assets.file('logo-word.png', blob);
    }

    const conventions = folder.folder('conventions')!;
    conventions.file('brand.json', JSON.stringify({
      company: brand.company, short: brand.short, prefix: brand.prefix, org: brand.org, brandColor: brand.brandColor,
    }, null, 2));

    const tmpl = folder.folder('templates')!;
    tmpl.file('review-status.json', JSON.stringify(
      templates.map(({ id: _, ...rest }) => rest), null, 2
    ));

    const blob = await zip.generateAsync({ type: 'blob' });
    saveAs(blob, `atlas-bundle-v${useStore.getState().bundleVersion}.zip`);
  };

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Export Bundle</h1>
        <p className="text-gray-500 mt-1">Generate the config bundle that your team's Atlas plugin will read.</p>
      </div>

      <div className="bg-white rounded-xl border border-gray-200 p-6">
        <h2 className="text-sm font-semibold text-gray-400 uppercase tracking-wider mb-4">Pre-flight checks</h2>
        <div className="space-y-3">
          {checks.map((c) => (
            <div key={c.label} className="flex items-center gap-3">
              {c.ok ? (
                <svg className="w-5 h-5 text-green-500" fill="none" viewBox="0 0 24 24" strokeWidth={2} stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" d="M9 12.75 11.25 15 15 9.75M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0Z" />
                </svg>
              ) : (
                <svg className="w-5 h-5 text-amber-500" fill="none" viewBox="0 0 24 24" strokeWidth={2} stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" d="M12 9v3.75m9-.75a9 9 0 1 1-18 0 9 9 0 0 1 18 0Zm-9 3.75h.008v.008H12v-.008Z" />
                </svg>
              )}
              <span className={`text-sm ${c.ok ? 'text-gray-700' : 'text-amber-700'}`}>{c.label}</span>
              {!c.ok && (
                <button
                  onClick={() => useStore.getState().setScreen(c.screen)}
                  className="text-xs text-navy-600 hover:underline"
                >
                  Fix
                </button>
              )}
            </div>
          ))}
        </div>
      </div>

      <div className="bg-white rounded-xl border border-gray-200 p-6">
        <h2 className="text-sm font-semibold text-gray-400 uppercase tracking-wider mb-2">Bundle contents preview</h2>
        <pre className="bg-gray-50 rounded-lg p-4 text-xs font-mono text-gray-600 overflow-x-auto">
{`atlas-bundle/
  atlas-config.json        ${brandReady ? '✓' : '…'}
  assets/
    logo.png               ${brand.logo ? '✓' : '—'}
    logo-pptx.png          ${brand.logo ? '✓' : '—'}
    logo-word.png          ${brand.logo ? '✓' : '—'}
  conventions/
    brand.json             ${brandReady ? '✓' : '…'}
  templates/
    review-status.json     ✓`}
        </pre>
      </div>

      <div className="flex items-center gap-4">
        <button
          onClick={handleExport}
          disabled={!allReady}
          className={`px-6 py-3 rounded-xl text-sm font-semibold transition-colors ${
            allReady
              ? 'bg-navy-700 text-white hover:bg-navy-800 shadow-lg shadow-navy-700/25'
              : 'bg-gray-200 text-gray-400 cursor-not-allowed'
          }`}
        >
          Download atlas-bundle.zip
        </button>
        {!allReady && (
          <p className="text-sm text-amber-600">Complete the checks above before exporting.</p>
        )}
      </div>

      <div className="bg-blue-50 border border-blue-200 rounded-xl p-4">
        <h3 className="text-sm font-semibold text-blue-900 mb-2">What to do with the bundle</h3>
        <ol className="text-sm text-blue-800 space-y-1 list-decimal list-inside">
          <li>Place <code className="bg-blue-100 px-1 rounded text-xs">atlas-bundle.zip</code> in your shared workspace folder</li>
          <li>Each consultant runs <code className="bg-blue-100 px-1 rounded text-xs">/setup</code> in Claude Code — it reads the bundle automatically</li>
          <li>Run <code className="bg-blue-100 px-1 rounded text-xs">/doctor</code> to verify everything is configured</li>
        </ol>
      </div>
    </div>
  );
}
