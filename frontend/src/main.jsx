import { createRoot } from 'react-dom/client';
import { BrowserRouter } from 'react-router-dom';
import App from './App';
import { ThemeProvider } from './components/Theme';
import './styles.css';
import './layouts/shell.css';

createRoot(document.getElementById('root')).render(<BrowserRouter><ThemeProvider><App /></ThemeProvider></BrowserRouter>);
