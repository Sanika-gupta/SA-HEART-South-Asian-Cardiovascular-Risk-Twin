import { Outlet, NavLink } from 'react-router-dom';

export default function App() {
  return (
    <>
      <nav>
        <div className="container">
          <span className="logo">CAD PulseDigitalTwin</span>
          <NavLink to="/" end>Home</NavLink>
          <NavLink to="/assess">Risk check</NavLink>
          <NavLink to="/whatif">What-if</NavLink>
          <NavLink to="/comparison">Models</NavLink>
          <NavLink to="/genetics">Genetics</NavLink>
          <NavLink to="/evidence">Evidence</NavLink>
          <NavLink to="/about">About</NavLink>
        </div>
      </nav>
      <main className="page">
        <div className="container">
          <Outlet />
          <div className="disclaimer">
            For education and research only. This is not medical advice. Decisions about treatment should be made with a doctor.
          </div>
        </div>
      </main>
    </>
  );
}
