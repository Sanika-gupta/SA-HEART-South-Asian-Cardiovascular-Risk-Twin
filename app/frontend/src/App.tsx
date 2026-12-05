import { useState } from 'react';
import { Outlet, NavLink } from 'react-router-dom';

export default function App() {
  const [theme, setTheme] = useState<'light' | 'dark'>('light');

  const toggleTheme = () => {
    const next = theme === 'light' ? 'dark' : 'light';
    setTheme(next);
    document.documentElement.setAttribute('data-theme', next);
  };

  return (
    <>
      <nav>
        <div className="container">
          <span className="logo">CAD PulseDigitalTwin</span>
          <NavLink to="/">Home</NavLink>
          <NavLink to="/assess">Risk Assessment</NavLink>
          <NavLink to="/whatif">What-If</NavLink>
          <NavLink to="/comparison">Models</NavLink>
          <NavLink to="/genetics">Genetics</NavLink>
          <NavLink to="/evidence">Evidence</NavLink>
          <NavLink to="/about">About</NavLink>
          <button className="btn" onClick={toggleTheme} style={{ marginLeft: 'auto', padding: '6px 12px', fontSize: 13 }}>
            {theme === 'light' ? 'Dark' : 'Light'}
          </button>
        </div>
      </nav>
      <main className="page">
        <div className="container">
          <Outlet />
          <div className="disclaimer">
            This tool is for educational and research purposes only. It is not medical advice.
            Clinical decisions should be made by qualified healthcare professionals.
          </div>
        </div>
      </main>
    </>
  );
}
