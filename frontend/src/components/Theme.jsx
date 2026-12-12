import { createContext, useContext, useEffect, useLayoutEffect, useState } from 'react';
import { Monitor, Moon, Sun } from 'lucide-react';

const Theme = createContext(null);
const scheme = window.matchMedia('(prefers-color-scheme: dark)');
const options = [['light', 'Sáng', Sun], ['dark', 'Tối', Moon], ['system', 'Theo hệ thống', Monitor]];

export function ThemeProvider({ children }) {
  const [choice, setChoice] = useState(document.documentElement.dataset.preference);
  const [systemDark, setSystemDark] = useState(scheme.matches);
  const dark = choice === 'system' ? systemDark : choice === 'dark';

  useEffect(() => {
    const update = () => setSystemDark(scheme.matches);
    scheme.addEventListener('change', update);
    update();
    return () => scheme.removeEventListener('change', update);
  }, []);
  useLayoutEffect(() => {
    document.documentElement.dataset.theme = dark ? 'dark' : 'light';
    document.documentElement.style.colorScheme = dark ? 'dark' : 'light';
    document.documentElement.dataset.preference = choice;
  }, [choice, dark]);

  function choose(value) {
    setChoice(value);
    try { localStorage.setItem('similarity.theme', value); }
    catch { /* Storage may be disabled. The current tab still keeps the selection. */ }
  }
  return <Theme.Provider value={{ dark, choice, choose }}>{children}</Theme.Provider>;
}

export function ThemeToggle() {
  const { dark, choose } = useContext(Theme);
  const label = dark ? 'Chuyển sang giao diện sáng' : 'Chuyển sang giao diện tối';
  return <button type="button" className="icon theme-toggle" aria-label={label} title={label}
    onClick={() => choose(dark ? 'light' : 'dark')}><Sun size={20} /></button>;
}

export function ThemeSettings() {
  const { choice, choose } = useContext(Theme);
  return <fieldset className="theme-options">
    <legend className="sr-only">Chế độ giao diện</legend>
    {options.map(([key, label, Icon]) => <label key={key}>
      <input type="radio" className="sr-only" name="theme" value={key}
        checked={choice === key} onChange={() => choose(key)} />
      <Icon size={17} />{label}
    </label>)}
  </fieldset>;
}
