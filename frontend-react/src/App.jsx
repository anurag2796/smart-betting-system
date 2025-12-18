import { WalletProvider } from './context/WalletContext';
import Dashboard from './pages/Dashboard';
import './App.css';

function App() {
  return (
    <WalletProvider>
      <Dashboard />
    </WalletProvider>
  );
}

export default App;

