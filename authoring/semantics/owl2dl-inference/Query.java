import java.io.File;
import java.util.HashSet;
import org.semanticweb.HermiT.Reasoner;
import org.semanticweb.owlapi.apibinding.OWLManager;
import org.semanticweb.owlapi.io.FileDocumentSource;
import org.semanticweb.owlapi.io.RDFParserMetaData;
import org.semanticweb.owlapi.model.*;
import org.semanticweb.owlapi.profiles.OWL2DLProfile;

// Source-file mode uses the OWL API and HermiT shipped in the selected Owlready2 installation.
class Query {
    public static void main(String[] args) throws Exception {
        OWLOntologyManager manager = OWLManager.createOWLOntologyManager();
        OWLOntology ontology = manager.loadOntologyFromOntologyDocument(
            new FileDocumentSource(new File(args[0])),
            new OWLOntologyLoaderConfiguration());
        OWLOntologyFormat format = manager.getOntologyFormat(ontology);
        if (!(format.getOntologyLoaderMetaData() instanceof RDFParserMetaData)) {
            System.out.println("unsupported_format");
            return;
        }
        RDFParserMetaData metadata = (RDFParserMetaData) format.getOntologyLoaderMetaData();
        if (!metadata.getUnparsedTriples().isEmpty()) {
            System.out.println("unparsed_triples");
            return;
        }
        // OWL Direct Semantics assigns no logical meaning to annotations.
        manager.removeAxioms(ontology, ontology.getAxioms(AxiomType.ANNOTATION_ASSERTION));
        for (OWLAxiom axiom : new HashSet<OWLAxiom>(ontology.getAxioms())) {
            if (axiom.isAnnotated()) {
                manager.removeAxiom(ontology, axiom);
                manager.addAxiom(ontology, axiom.getAxiomWithoutAnnotations());
            }
        }
        var profile = new OWL2DLProfile().checkOntology(ontology);
        if (!profile.isInProfile() ||
            !ontology.getImportsDeclarations().isEmpty() || !ontology.getAxioms(AxiomType.SWRL_RULE).isEmpty()) {
            System.out.println("unsupported_profile");
            return;
        }
        Reasoner engine = new Reasoner(ontology);
        try {
            if (!engine.isConsistent()) {
                System.out.println("inconsistent");
                return;
            }
            if (args[1].equals("consistency")) {
                System.out.println("consistent");
                return;
            }
            OWLDataFactory data = manager.getOWLDataFactory();
            IRI left = IRI.create(args[3]);
            OWLClass target = data.getOWLClass(IRI.create(args[4]));
            OWLAxiom axiom;
            OWLClassExpression subject;
            if (args[1].equals("subclass")) {
                subject = data.getOWLClass(left);
                axiom = data.getOWLSubClassOfAxiom(subject, target);
            } else if (args[1].equals("entailment")) {
                OWLNamedIndividual individual = data.getOWLNamedIndividual(left);
                subject = data.getOWLObjectOneOf(individual);
                axiom = data.getOWLClassAssertionAxiom(target, individual);
            } else {
                throw new IllegalArgumentException("Unsupported query");
            }
            // The checker asks whether a counterexample could exist in any model.
            boolean entailed = args[2].equals("check")
                ? !engine.isSatisfiable(data.getOWLObjectIntersectionOf(
                    subject, data.getOWLObjectComplementOf(target)))
                : engine.isEntailed(axiom);
            System.out.println(entailed ? "entailed" : "not_entailed");
        } finally {
            engine.dispose();
        }
    }
}
