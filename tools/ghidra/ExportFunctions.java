// 导出所有非 thunk / 非 external 函数信息至 CSV：address,size,name,callers,callees
// 用法: -postScript ExportFunctions.java <out.csv>
// @category OpenGrief

import java.io.PrintWriter;

import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.Function;
import ghidra.util.task.TaskMonitor;

public class ExportFunctions extends GhidraScript {
    @Override
    protected void run() throws Exception {
        String out = getScriptArgs()[0];
        int count = 0;
        try (PrintWriter w = new PrintWriter(out, "UTF-8")) {
            w.println("address,size,name,callers,callees");
            for (Function f : currentProgram.getFunctionManager().getFunctions(true)) {
                if (f.isThunk() || f.isExternal()) {
                    continue;
                }
                w.printf("0x%08x,%d,%s,%d,%d%n",
                    f.getEntryPoint().getOffset(),
                    f.getBody().getNumAddresses(),
                    f.getName(),
                    f.getCallingFunctions(TaskMonitor.DUMMY).size(),
                    f.getCalledFunctions(TaskMonitor.DUMMY).size());
                count++;
            }
        }
        println(String.format("REPORT: exported %d functions to %s", count, out));
    }
}
