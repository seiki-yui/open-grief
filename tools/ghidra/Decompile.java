// 导出指定地址区间（或全量）函数的 Ghidra 伪代码到 <outdir>/<addr>.c
// 用法:
//   -postScript Decompile.java <outdir>
//   -postScript Decompile.java <outdir> <start_hex> <end_hex>
// @category OpenGrief

import java.io.File;
import java.io.PrintWriter;
import java.util.ArrayList;
import java.util.List;

import ghidra.app.decompiler.DecompInterface;
import ghidra.app.decompiler.DecompileResults;
import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.Function;

public class Decompile extends GhidraScript {
    private static long parseHex(String s) {
        String clean = s.trim();
        if (clean.startsWith("0x") || clean.startsWith("0X")) {
            clean = clean.substring(2);
        }
        return Long.parseUnsignedLong(clean, 16);
    }

    @Override
    protected void run() throws Exception {
        String[] args = getScriptArgs();
        File out = new File(args[0]);
        out.mkdirs();

        boolean hasRange = args.length >= 3;
        long startAddr = hasRange ? parseHex(args[1]) : 0L;
        long endAddr = hasRange ? parseHex(args[2]) : Long.MAX_VALUE;

        List<Function> funcs = new ArrayList<>();
        for (Function f : currentProgram.getFunctionManager().getFunctions(true)) {
            if (f.isThunk() || f.isExternal()) {
                continue;
            }
            long addr = f.getEntryPoint().getOffset();
            if (addr >= startAddr && addr < endAddr) {
                funcs.add(f);
            }
        }

        DecompInterface decompiler = new DecompInterface();
        decompiler.openProgram(currentProgram);
        int failed = 0;
        for (Function f : funcs) {
            if (monitor.isCancelled()) {
                break;
            }
            long addr = f.getEntryPoint().getOffset();
            DecompileResults r = decompiler.decompileFunction(f, 60, monitor);
            try (PrintWriter w = new PrintWriter(new File(out, String.format("%08x.c", addr)), "UTF-8")) {
                w.printf("// %s at 0x%08x, %d bytes%n", f.getName(), addr, f.getBody().getNumAddresses());
                if (r.decompileCompleted()) {
                    w.print(r.getDecompiledFunction().getC());
                } else {
                    w.println("// decompilation failed: " + r.getErrorMessage());
                    failed++;
                }
            }
        }
        decompiler.dispose();
        println(String.format("REPORT: decompiled %d functions to %s, %d failed", funcs.size() - failed, out, failed));
    }
}
