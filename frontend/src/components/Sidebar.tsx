
import { NavLink } from 'react-router-dom';
import { useProjectStore } from '../store/projectStore';

import {
  ScanLine,
  LayoutDashboard,
  SquarePlus,
  Layers,
  ScanSearch,
  BrainCircuit,
  Cpu,
  Network,
  Camera,
  ClipboardCheck,
  Database,
  Cable
} from 'lucide-react';

const workplaceItems = [
  {
    name: 'Dashboard',
    path: '/',
    icon: LayoutDashboard
  },
  {
    name: 'Create Demo',
    path: '/create-demo',
    icon: SquarePlus
  },
  {
    name: 'Domain Selection',
    path: '/domain-selection',
    icon: Layers
  },
  {
    name: 'Inspection Setup',
    path: '/inspection-setup',
    icon: ScanSearch
  },
  {
    name: 'AI Model Library',
    path: '/models',
    icon: BrainCircuit
  },
  {
    name: 'Hardware Setup',
    path: '/hardware',
    icon: Cpu
  },
  {
    name: 'Connectivity',
    path: '/connectivity',
    icon: Network
  },
  {
    name: 'Image Capture',
    path: '/image-capture',
    icon: Camera
  },
  {
    name: 'Inspection Results',
    path: '/results',
    icon: ClipboardCheck
  }
];

const systemItems = [
  {
    name: 'Traceability Database',
    path: '/traceability',
    icon: Database
  },
  {
    name: 'PLC Output',
    path: '/plc-output',
    icon: Cable
  }
];

export default function Sidebar() {
  const activeProject = useProjectStore((state) => state.activeProject);

  return (
    <aside className="sidebar">

      {/* Brand */}
      <div className="sidebar-brand">
        <ScanLine size={34} color="#3b82f6" />

        <div>
          <h2>
            SightOps<span>AI</span>
          </h2>

          <p>VISION INSPECTION PLATFORM</p>
        </div>
      </div>

      {/* Navigation */}
      <nav className="sidebar-navigation">

        <div className="nav-label">
          WORKPLACE
        </div>

        {workplaceItems.map((item) => (
          <NavLink
            key={item.path}
            to={
              activeProject
              && ['/domain-selection', '/inspection-setup', '/models'].includes(item.path)
                ? `${item.path}?projectId=${encodeURIComponent(activeProject.id)}`
                : item.path
            }
            end={item.path === '/'}
            className={({ isActive }) =>
              `nav-link ${isActive ? 'active' : ''}`
            }
          >
            <item.icon size={19} />
            <span>{item.name}</span>
          </NavLink>
        ))}

        <div className="sidebar-divider" />

        <div className="nav-label">
          SYSTEM
        </div>

        {systemItems.map((item) => (
          <NavLink
            key={item.path}
            to={item.path}
            className={({ isActive }) =>
              `nav-link ${isActive ? 'active' : ''}`
            }
          >
            <item.icon size={19} />
            <span>{item.name}</span>
          </NavLink>
        ))}

      </nav>

      {/* Development Environment */}
      <div className="sidebar-footer">

        <div className="environment-status">
          <span className="environment-dot" />

          <span>
            Development Environment
          </span>
        </div>

        <p className="sidebar-version">
          SightOpsAI v1.0.0
        </p>

      </div>

    </aside>
  );
}
