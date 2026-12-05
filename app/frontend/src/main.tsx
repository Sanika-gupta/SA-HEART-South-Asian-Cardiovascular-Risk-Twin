import React from 'react';
import ReactDOM from 'react-dom/client';
import { BrowserRouter, Routes, Route } from 'react-router-dom';
import App from './App';
import Home from './pages/Home';
import RiskAssessment from './pages/RiskAssessment';
import RiskResult from './pages/RiskResult';
import WhatIf from './pages/WhatIf';
import ModelComparison from './pages/ModelComparison';
import Genetics from './pages/Genetics';
import Evidence from './pages/Evidence';
import About from './pages/About';
import './index.css';

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<App />}>
          <Route index element={<Home />} />
          <Route path="assess" element={<RiskAssessment />} />
          <Route path="result" element={<RiskResult />} />
          <Route path="whatif" element={<WhatIf />} />
          <Route path="comparison" element={<ModelComparison />} />
          <Route path="genetics" element={<Genetics />} />
          <Route path="evidence" element={<Evidence />} />
          <Route path="about" element={<About />} />
        </Route>
      </Routes>
    </BrowserRouter>
  </React.StrictMode>,
);
