import { useState } from 'react';
import { Sidebar, MobileHeader } from './components/Sidebar';
import { DashboardScreen } from './screens/DashboardScreen';
import { BrandScreen } from './screens/BrandScreen';
import { TeamScreen } from './screens/TeamScreen';
import { TemplatesScreen } from './screens/TemplatesScreen';
import { GuardrailsScreen } from './screens/GuardrailsScreen';
import { IntegrationsScreen } from './screens/IntegrationsScreen';
import { ExportScreen } from './screens/ExportScreen';
import { useStore } from './store/store';

const SCREENS = {
  dashboard: DashboardScreen,
  brand: BrandScreen,
  team: TeamScreen,
  templates: TemplatesScreen,
  guardrails: GuardrailsScreen,
  integrations: IntegrationsScreen,
  export: ExportScreen,
} as const;

function App() {
  const currentScreen = useStore((s) => s.currentScreen);
  const Screen = SCREENS[currentScreen];
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  return (
    <div className="flex min-h-screen bg-gray-50">
      <Sidebar mobileOpen={mobileMenuOpen} onClose={() => setMobileMenuOpen(false)} />
      <div className="flex-1 min-w-0 flex flex-col">
        <MobileHeader onMenuOpen={() => setMobileMenuOpen(true)} />
        <main className="flex-1 p-4 md:p-8 max-w-5xl">
          <Screen />
        </main>
      </div>
    </div>
  );
}

export default App;
