from eeg_analysis.pipelines.age_groups import AgeGroupsPipeline
from eeg_analysis.pipelines.base import BatchPipeline
from eeg_analysis.pipelines.females import FemalesPipeline
from eeg_analysis.pipelines.new_electrodes import NewElectrodesPipeline

PIPELINES = {
    "new-electrodes": NewElectrodesPipeline,
    "age-groups": AgeGroupsPipeline,
    "females": FemalesPipeline,
}

__all__ = [
    "AgeGroupsPipeline",
    "BatchPipeline",
    "FemalesPipeline",
    "NewElectrodesPipeline",
    "PIPELINES",
]
