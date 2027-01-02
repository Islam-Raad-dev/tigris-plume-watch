import { BrowserRouter, Route, Routes } from 'react-router-dom';

function PlaceholderHome() {
  return (
    <main id="main-content">
      <h1>مرصد بقعة دجلة</h1>
    </main>
  );
}

export function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="*" element={<PlaceholderHome />} />
      </Routes>
    </BrowserRouter>
  );
}
