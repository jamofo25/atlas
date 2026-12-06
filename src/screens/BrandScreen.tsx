import { useCallback } from 'react';
import { useStore } from '../store/store';

function slugify(s: string) {
  return s.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
}

function suggestPrefix(short: string) {
  const s = short.replace(/[^a-zA-Z]/g, '').toLowerCase();
  return s.length >= 2 ? s.slice(0, 2) : s;
}

export function BrandScreen() {
  const { brand, setBrand } = useStore();

  const onLogoUpload = useCallback((e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => setBrand({ logo: reader.result as string, logoFilename: file.name });
    reader.readAsDataURL(file);
  }, [setBrand]);

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Brand & Identity</h1>
        <p className="text-gray-500 mt-1">Set your company identity. This drives the rebrand across the entire plugin.</p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
        <div className="lg:col-span-2 space-y-6">
          <div className="bg-white rounded-xl border border-gray-200 p-6 space-y-5">
            <h2 className="text-sm font-semibold text-gray-400 uppercase tracking-wider">Company details</h2>

            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Company name</label>
              <input
                type="text"
                value={brand.company}
                onChange={(e) => {
                  const company = e.target.value;
                  const words = company.trim().split(/\s+/);
                  const newShort = words[0] || '';
                  const oldShort = brand.company.trim().split(/\s+/)[0] || '';
                  const updates: Record<string, string> = { company };
                  if (!brand.short || brand.short === oldShort) {
                    updates.short = newShort;
                    if (!brand.prefix || brand.prefix === suggestPrefix(brand.short)) {
                      updates.prefix = suggestPrefix(newShort);
                    }
                  }
                  if (!brand.org || brand.org === slugify(brand.company)) {
                    updates.org = slugify(company);
                  }
                  setBrand(updates);
                }}
                placeholder="Acme Solutions"
                className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-navy-500 focus:border-navy-500 outline-none"
              />
            </div>

            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">Short name</label>
                <input
                  type="text"
                  value={brand.short}
                  onChange={(e) => {
                    const short = e.target.value;
                    const updates: Record<string, string> = { short };
                    if (!brand.prefix || brand.prefix === suggestPrefix(brand.short)) {
                      updates.prefix = suggestPrefix(short);
                    }
                    setBrand(updates);
                  }}
                  placeholder="Acme"
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-navy-500 focus:border-navy-500 outline-none"
                />
                <p className="text-xs text-gray-400 mt-1">Used in folder names and references</p>
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">Prefix</label>
                <input
                  type="text"
                  value={brand.prefix}
                  onChange={(e) => setBrand({ prefix: e.target.value.toLowerCase().replace(/[^a-z0-9]/g, '').slice(0, 10) })}
                  placeholder="ac"
                  maxLength={10}
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-navy-500 focus:border-navy-500 outline-none font-mono"
                />
                <p className="text-xs text-gray-400 mt-1">2-10 chars for script IDs, CSS, tickets</p>
              </div>
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Org slug</label>
              <input
                type="text"
                value={brand.org}
                onChange={(e) => setBrand({ org: e.target.value.toLowerCase().replace(/[^a-z0-9-]/g, '') })}
                placeholder="acme-solutions"
                className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-navy-500 focus:border-navy-500 outline-none font-mono"
              />
              <p className="text-xs text-gray-400 mt-1">GitHub org or domain slug</p>
            </div>
          </div>

          <div className="bg-white rounded-xl border border-gray-200 p-6 space-y-5">
            <h2 className="text-sm font-semibold text-gray-400 uppercase tracking-wider">Branding</h2>

            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Brand color</label>
              <div className="flex items-center gap-3">
                <input
                  type="color"
                  value={brand.brandColor}
                  onChange={(e) => setBrand({ brandColor: e.target.value })}
                  className="w-10 h-10 rounded-lg border border-gray-300 cursor-pointer"
                />
                <input
                  type="text"
                  value={brand.brandColor}
                  onChange={(e) => setBrand({ brandColor: e.target.value })}
                  className="w-28 px-3 py-2 border border-gray-300 rounded-lg font-mono text-sm focus:ring-2 focus:ring-navy-500 focus:border-navy-500 outline-none"
                />
              </div>
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Company logo</label>
              <div className="border-2 border-dashed border-gray-300 rounded-lg p-6 text-center hover:border-navy-400 transition-colors">
                {brand.logo ? (
                  <div className="space-y-3">
                    <img src={brand.logo} alt="Logo" className="max-h-20 mx-auto" />
                    <p className="text-sm text-gray-500">{brand.logoFilename}</p>
                    <button onClick={() => setBrand({ logo: null, logoFilename: null })} className="text-sm text-red-600 hover:underline">
                      Remove
                    </button>
                  </div>
                ) : (
                  <label className="cursor-pointer space-y-2 block">
                    <svg className="w-8 h-8 mx-auto text-gray-400" fill="none" viewBox="0 0 24 24" strokeWidth={1.5} stroke="currentColor">
                      <path strokeLinecap="round" strokeLinejoin="round" d="M3 16.5v2.25A2.25 2.25 0 0 0 5.25 21h13.5A2.25 2.25 0 0 0 21 18.75V16.5m-13.5-9L12 3m0 0 4.5 4.5M12 3v13.5" />
                    </svg>
                    <p className="text-sm text-gray-500">Upload PNG (min 400px wide)</p>
                    <input type="file" accept="image/png" onChange={onLogoUpload} className="hidden" />
                  </label>
                )}
              </div>
            </div>
          </div>
        </div>

        <div className="space-y-6">
          <div className="bg-white rounded-xl border border-gray-200 p-6">
            <h2 className="text-sm font-semibold text-gray-400 uppercase tracking-wider mb-4">Live preview</h2>

            <div className="space-y-4">
              <div className="p-4 bg-gray-50 rounded-lg">
                <div className="text-xs text-gray-400 mb-2">Plugin icon</div>
                <div
                  className="w-16 h-16 rounded-2xl flex items-center justify-center text-white font-bold text-2xl mx-auto"
                  style={{ background: brand.brandColor }}
                >
                  {brand.short ? brand.short[0].toUpperCase() : 'A'}
                </div>
              </div>

              <div className="p-4 bg-gray-50 rounded-lg">
                <div className="text-xs text-gray-400 mb-2">SuiteScript filename</div>
                <code className="text-sm bg-gray-200 px-2 py-1 rounded font-mono">
                  {brand.prefix || 'ac'}_ue_xyz_print_button.js
                </code>
              </div>

              <div className="p-4 bg-gray-50 rounded-lg">
                <div className="text-xs text-gray-400 mb-2">Ticket format</div>
                <code className="text-sm bg-gray-200 px-2 py-1 rounded font-mono">
                  {(brand.prefix || 'AC').toUpperCase()}-0042
                </code>
              </div>

              <div className="p-4 bg-gray-50 rounded-lg">
                <div className="text-xs text-gray-400 mb-2">SOW header</div>
                <div className="text-sm font-semibold text-gray-700">
                  {brand.company || 'Your Company'} — Statement of Work
                </div>
              </div>

              <div className="p-4 bg-gray-50 rounded-lg">
                <div className="text-xs text-gray-400 mb-2">FileCabinet path</div>
                <code className="text-xs bg-gray-200 px-2 py-1 rounded font-mono">
                  SuiteScripts/{brand.short || 'YourCo'}/
                </code>
              </div>
            </div>
          </div>

          {brand.company && brand.short && brand.prefix.length >= 2 && (
            <div className="bg-green-50 border border-green-200 rounded-xl p-4 flex items-start gap-3">
              <svg className="w-5 h-5 text-green-600 flex-shrink-0 mt-0.5" fill="none" viewBox="0 0 24 24" strokeWidth={2} stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" d="M9 12.75 11.25 15 15 9.75M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0Z" />
              </svg>
              <div className="text-sm text-green-800">Brand identity is complete. Move on to Team.</div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
