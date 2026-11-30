import de.uni_mannheim.informatik.dws.melt.matching_data.GoldStandardCompleteness;
import de.uni_mannheim.informatik.dws.melt.matching_eval.evaluator.metric.cm.ConfusionMatrix;
import de.uni_mannheim.informatik.dws.melt.matching_eval.evaluator.metric.cm.ConfusionMatrixMetric;
import de.uni_mannheim.informatik.dws.melt.yet_another_alignment_api.Alignment;
import de.uni_mannheim.informatik.dws.melt.yet_another_alignment_api.AlignmentParser;
import de.uni_mannheim.informatik.dws.melt.yet_another_alignment_api.Correspondence;

import java.io.File;
import java.util.Arrays;

/**
 * Scores kgmatch alignments with MELT's own evaluator, the way the OAEI knowledge graph track
 * does: ConfusionMatrixMetric with GoldStandardCompleteness.PARTIAL_SOURCE_COMPLETE_TARGET_COMPLETE
 * (the completeness MELT 3.3's TrackRepository.Knowledgegraph.V4 declares). A system correspondence
 * that is not in the reference counts as a false positive only if its source or its target
 * appears in the reference.
 *
 * Besides the whole alignment, it scores each kind of entity (resource = wiki page, class,
 * property). It keeps the correspondences whose two DBkWik URIs both have that kind's path
 * segment, in the system and the reference alike.
 *
 * usage: java ScoreKgTrack REFERENCE_DIR RUN_NAME=RUN_DIR ...   (CSV on stdout)
 */
public class ScoreKgTrack {
    static final String[] KINDS = {"all", "resource", "class", "property"};

    public static void main(String[] args) throws Exception {
        File[] refs = new File(args[0]).listFiles((d, n) -> n.endsWith(".rdf"));
        Arrays.sort(refs);
        System.out.println("run,pair,kind,reference,system,tp,fp,fn,precision,recall,f1");
        ConfusionMatrixMetric metric = new ConfusionMatrixMetric();
        for (int i = 1; i < args.length; i++) {
            String name = args[i].substring(0, args[i].indexOf('=')), dir = args[i].substring(args[i].indexOf('=') + 1);
            for (File ref : refs) {
                String pair = ref.getName().replaceAll("\\.rdf$", "");
                Alignment reference = AlignmentParser.parse(ref);
                Alignment system = AlignmentParser.parse(new File(dir, pair + "/alignment.rdf"));
                for (String kind : KINDS) {
                    Alignment r = only(reference, kind), s = only(system, kind);
                    ConfusionMatrix cm = metric.compute(r, s, GoldStandardCompleteness.PARTIAL_SOURCE_COMPLETE_TARGET_COMPLETE);  // reference first
                    System.out.printf("%s,%s,%s,%d,%d,%d,%d,%d,%.6f,%.6f,%.6f%n", name, pair, kind, r.size(), s.size(),
                            cm.getTruePositiveSize(), cm.getFalsePositiveSize(), cm.getFalseNegativeSize(),
                            cm.getPrecision(), cm.getRecall(), cm.getF1measure());
                }
            }
        }
    }

    static Alignment only(Alignment a, String kind) {
        if (kind.equals("all")) return a;
        String seg = "/" + kind + "/";
        Alignment out = new Alignment();
        for (Correspondence c : a)
            if (c.getEntityOne().contains(seg) && c.getEntityTwo().contains(seg)) out.add(c);
        return out;
    }
}
