import React from "react";
import { NavLink } from "react-router-dom";
import { TrendingUp } from "lucide-react";

export default function Navbar() {
  return (
    <nav className="sticky top-0 z-50 bg-gray-950/90 backdrop-blur border-b border-gray-800">
      <div className="max-w-screen-2xl mx-auto px-4 sm:px-6 flex items-center h-14 gap-4">
        {/* Logo */}
        <NavLink to="/" className="flex items-center gap-2 font-bold text-white text-base shrink-0">
          <TrendingUp className="w-5 h-5 text-blue-400" />
          <span>Stock Evaluation Dashboard</span>
          <span className="text-[10px] text-blue-400 border border-blue-800 rounded px-1.5 py-0.5 ml-1">
            NSE · BSE · NYSE
          </span>
        </NavLink>

        {/* Right */}
        <div className="ml-auto flex items-center gap-3 text-xs text-gray-500">
          <span>Data: Yahoo Finance</span>
          <span className="hidden sm:inline">· Free, no API key</span>
        </div>
      </div>
    </nav>
  );
}
