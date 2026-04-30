import { PhaserGame } from './components/PhaserGame';
import { GameUI } from './components/GameUI';
import { useGameStore } from './store/useGameStore';
import './App.css';

function App() {
  const mode = useGameStore((state) => state.mode);

  return (
    <div className={`app app-${mode}`}>
      <PhaserGame />
      <GameUI />
    </div>
  );
}

export default App;
