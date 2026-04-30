import { PhaserGame } from './components/PhaserGame';
import { GameUI } from './components/GameUI';
import './App.css';

function App() {
  return (
    <div className="app relative w-screen h-screen overflow-hidden bg-slate-900">
      <PhaserGame />
      <GameUI />
    </div>
  );
}

export default App;
