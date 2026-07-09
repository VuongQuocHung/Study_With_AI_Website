import React from 'react';
import { Outlet } from 'react-router-dom';
import Sidebar, { SidebarProvider } from './Sidebar';
import Header from './Header';
import ChatbotWidget from './ChatbotWidget';

const Layout: React.FC = () => {
  return (
    <SidebarProvider>
      <div className="flex min-h-screen bg-background">
        {/* Sidebar — responsive widths handled internally */}
        <Sidebar />

        {/* Main area — offset by sidebar width per breakpoint */}
        {/* mobile: no offset | tablet(sm): 64px (w-16) | desktop(lg): 240px (w-60) */}
        <div className="flex flex-1 flex-col ml-0 sm:ml-16 lg:ml-60 min-w-0">
          <Header />
          <main className="flex-1 p-4 sm:p-6 overflow-x-hidden">
            <Outlet />
          </main>
        </div>

        <ChatbotWidget />
      </div>
    </SidebarProvider>
  );
};

export default Layout;
