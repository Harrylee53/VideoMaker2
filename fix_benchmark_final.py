#!/usr/bin/env python3
"""
Targeted fix to add benchmark tab method properly
"""

def fix_benchmark_tab():
    """Add the benchmark tab method correctly."""
    
    with open('/home/engine/project/GUInew_optimized.py', 'r') as f:
        content = f.read()
    
    # Find the simplified benchmark tab method and replace it with full implementation
    old_simple = '''    def _setup_benchmark_tab(self):
        """Setup the benchmark tab with configuration management and results display."""
        benchmark_frame = ttk.Frame(self.notebook)
        self.notebook.add(benchmark_frame, text="Benchmark")
        
        # Create a simple label for now
        ttk.Label(benchmark_frame, text="Benchmark functionality is available!").pack(pady=20)
        
        # Initialize benchmark data
        self.benchmark_configs = {}
        self.benchmark_results_files = []'''
    
    # The full implementation (this will replace the simple one)
    full_implementation = '''    def _setup_benchmark_tab(self):
        """Setup the benchmark tab with configuration management and results display."""
        benchmark_frame = ttk.Frame(self.notebook)
        self.notebook.add(benchmark_frame, text="Benchmark")
        
        # Create main container with paned window
        main_paned = ttk.PanedWindow(benchmark_frame, orient=tk.HORIZONTAL)
        main_paned.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # Left panel - Configuration and controls
        left_frame = ttk.Frame(main_paned)
        main_paned.add(left_frame, weight=1)
        
        # Right panel - Results and comparison
        right_frame = ttk.Frame(main_paned)
        main_paned.add(right_frame, weight=2)
        
        # === LEFT PANEL SETUP ===
        
        # Benchmark Configurations
        config_label = ttk.Label(left_frame, text="Benchmark Configurations", font=("Arial", 12, "bold"))
        config_label.pack(pady=(10, 5))
        
        # Config list frame
        config_list_frame = ttk.LabelFrame(left_frame, text="Saved Configurations")
        config_list_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
        
        # Config listbox with scrollbar
        config_scroll = ttk.Scrollbar(config_list_frame)
        config_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.benchmark_config_listbox = tk.Listbox(config_list_frame, yscrollcommand=config_scroll.set, height=8)
        self.benchmark_config_listbox.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        config_scroll.config(command=self.benchmark_config_listbox.yview)
        
        # Config buttons
        config_btn_frame = ttk.Frame(left_frame)
        config_btn_frame.pack(fill=tk.X, padx=10, pady=5)
        
        ttk.Button(config_btn_frame, text="New Config", command=self._new_benchmark_config).pack(side=tk.LEFT, padx=2)
        ttk.Button(config_btn_frame, text="Edit Config", command=self._edit_benchmark_config).pack(side=tk.LEFT, padx=2)
        ttk.Button(config_btn_frame, text="Delete Config", command=self._delete_benchmark_config).pack(side=tk.LEFT, padx=2)
        ttk.Button(config_btn_frame, text="Save Config", command=self._save_benchmark_config).pack(side=tk.LEFT, padx=2)
        
        # Benchmark execution
        exec_label = ttk.Label(left_frame, text="Benchmark Execution", font=("Arial", 12, "bold"))
        exec_label.pack(pady=(20, 5))
        
        # Execution controls
        exec_frame = ttk.LabelFrame(left_frame, text="Run Benchmark")
        exec_frame.pack(fill=tk.X, padx=10, pady=5)
        
        # Progress display
        self.benchmark_progress_var = tk.StringVar(value="Ready to run benchmark")
        self.benchmark_progress_label = ttk.Label(exec_frame, textvariable=self.benchmark_progress_var)
        self.benchmark_progress_label.pack(pady=5)
        
        # Progress bar
        self.benchmark_progress_bar = ttk.Progressbar(exec_frame, mode='indeterminate')
        self.benchmark_progress_bar.pack(fill=tk.X, padx=5, pady=5)
        
        # Run button
        self.run_benchmark_btn = ttk.Button(exec_frame, text="Run Benchmark", command=self._run_benchmark)
        self.run_benchmark_btn.pack(pady=10)
        
        # === RIGHT PANEL SETUP ===
        
        # Results display
        results_label = ttk.Label(right_frame, text="Benchmark Results", font=("Arial", 12, "bold"))
        results_label.pack(pady=(10, 5))
        
        # Create notebook for results views
        results_notebook = ttk.Notebook(right_frame)
        results_notebook.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
        
        # Latest results tab
        latest_frame = ttk.Frame(results_notebook)
        results_notebook.add(latest_frame, text="Latest Results")
        
        # Latest results text with scrollbar
        latest_scroll = ttk.Scrollbar(latest_frame)
        latest_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.benchmark_results_text = scrolledtext.ScrolledText(latest_frame, height=15, wrap=tk.WORD)
        self.benchmark_results_text.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # Comparison tab
        comparison_frame = ttk.Frame(results_notebook)
        results_notebook.add(comparison_frame, text="Comparison")
        
        # Comparison controls
        comp_control_frame = ttk.Frame(comparison_frame)
        comp_control_frame.pack(fill=tk.X, padx=5, pady=5)
        
        ttk.Button(comp_control_frame, text="Refresh List", command=self._refresh_benchmark_list).pack(side=tk.LEFT, padx=2)
        ttk.Button(comp_control_frame, text="Compare Selected", command=self._compare_selected_benchmarks).pack(side=tk.LEFT, padx=2)
        ttk.Button(comp_control_frame, text="Export CSV", command=self._export_benchmark_csv).pack(side=tk.LEFT, padx=2)
        
        # Comparison results
        comp_scroll = ttk.Scrollbar(comparison_frame)
        comp_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.benchmark_comparison_text = scrolledtext.ScrolledText(comparison_frame, height=12, wrap=tk.WORD)
        self.benchmark_comparison_text.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # Initialize benchmark data
        self.benchmark_configs = {}
        self.benchmark_results_files = []
        self._load_benchmark_configs()
        self._refresh_benchmark_list()'''
    
    if old_simple in content:
        new_content = content.replace(old_simple, full_implementation)
        with open('/home/engine/project/GUInew_optimized.py', 'w') as f:
            f.write(new_content)
        print("Benchmark tab method properly implemented!")
        return True
    else:
        print("Simple benchmark tab method not found")
        return False

if __name__ == "__main__":
    if fix_benchmark_tab():
        print("✓ Benchmark tab successfully added to GUI")
    else:
        print("✗ Failed to add benchmark tab")