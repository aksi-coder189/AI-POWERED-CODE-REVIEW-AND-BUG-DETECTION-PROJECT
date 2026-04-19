/**
 * @file  complexity.cpp
 * @brief Clang LibTooling cyclomatic complexity analyser for C++ source files.
 *
 * Build:
 *   clang++ -o complexity complexity.cpp \
 *     $(llvm-config --cxxflags --ldflags --libs) \
 *     -lclangTooling -lclangASTMatchers -lclangFrontend \
 *     -lclangSerialization -lclangDriver -lclangParse \
 *     -lclangSema -lclangAnalysis -lclangEdit \
 *     -lclangAST -lclangLex -lclangBasic
 *
 * Usage:   ./complexity path/to/file.cpp --
 * Output:  JSON array  [{"name":"f","loc":10,"complexity":3}, ...]
 */

#include <clang/AST/ASTConsumer.h>
#include <clang/AST/RecursiveASTVisitor.h>
#include <clang/Frontend/CompilerInstance.h>
#include <clang/Frontend/FrontendAction.h>
#include <clang/Tooling/CommonOptionsParser.h>
#include <clang/Tooling/Tooling.h>
#include <llvm/Support/CommandLine.h>
#include <iostream>
#include <string>
#include <vector>

using namespace clang;
using namespace clang::tooling;

struct FuncInfo { std::string name; int loc = 0; int cc = 1; };

class CCVisitor : public RecursiveASTVisitor<CCVisitor> {
public:
    ASTContext *ctx;
    std::vector<FuncInfo> data;
    explicit CCVisitor(ASTContext *c) : ctx(c) {}

    bool VisitFunctionDecl(FunctionDecl *FD) {
        if (!FD->hasBody() || FD->isImplicit()) return true;
        FuncInfo fi;
        fi.name = FD->getQualifiedNameAsString();
        auto &SM = ctx->getSourceManager();
        fi.loc   = (int)(SM.getSpellingLineNumber(FD->getEndLoc())
                       - SM.getSpellingLineNumber(FD->getBeginLoc()) + 1);
        count(FD->getBody(), fi.cc);
        data.push_back(fi);
        return true;
    }

private:
    void count(Stmt *S, int &cc) {
        if (!S) return;
        if (isa<IfStmt>(S) || isa<ForStmt>(S) || isa<WhileStmt>(S) ||
            isa<DoStmt>(S)  || isa<SwitchCase>(S) || isa<CXXCatchStmt>(S))
            ++cc;
        if (auto *BO = dyn_cast<BinaryOperator>(S))
            if (BO->getOpcode() == BO_LAnd || BO->getOpcode() == BO_LOr)
                ++cc;
        for (Stmt *ch : S->children()) count(ch, cc);
    }
};

class CCConsumer : public ASTConsumer {
    ASTContext *ctx;
public:
    explicit CCConsumer(ASTContext *c) : ctx(c) {}
    void HandleTranslationUnit(ASTContext &Ctx) override {
        CCVisitor V(&Ctx);
        V.TraverseDecl(Ctx.getTranslationUnitDecl());
        std::cout << "[\n";
        for (size_t i = 0; i < V.data.size(); ++i) {
            const auto &r = V.data[i];
            std::cout << "  {\"name\":\"" << r.name
                      << "\",\"loc\":"    << r.loc
                      << ",\"complexity\":" << r.cc << "}";
            if (i + 1 < V.data.size()) std::cout << ",";
            std::cout << "\n";
        }
        std::cout << "]\n";
    }
};

class CCAction : public ASTFrontendAction {
public:
    std::unique_ptr<ASTConsumer>
    CreateASTConsumer(CompilerInstance &CI, llvm::StringRef) override {
        return std::make_unique<CCConsumer>(&CI.getASTContext());
    }
};

static llvm::cl::OptionCategory Cat("complexity options");

int main(int argc, const char **argv) {
    auto EP = CommonOptionsParser::create(argc, argv, Cat);
    if (!EP) { llvm::errs() << EP.takeError(); return 1; }
    ClangTool Tool(EP->getCompilations(), EP->getSourcePathList());
    return Tool.run(newFrontendActionFactory<CCAction>().get());
}
