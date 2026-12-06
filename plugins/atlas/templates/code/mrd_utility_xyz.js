/**
 * @NApiVersion 2.1
 * @NModuleScope Public
 *
 * MRD | XYZ Utility Library
 *
 * Feature-only helpers shared by the XYZ scripts. Anything a second client needs goes into
 * mrd_common_functions.js instead.
 */
define(['N/search'], (search) => {

    /**
     * Returns the type code of the transaction a record was created from.
     * @param {string|number} createdFromId - internal ID of the source transaction
     * @returns {string} transaction type, or an empty string when unknown
     */
    const getSourceType = (createdFromId) => {
        const lookup = search.lookupFields({ type: 'transaction', id: createdFromId, columns: ['type'] });
        return lookup.type && lookup.type[0] ? lookup.type[0].text : '';
    };

    return { getSourceType };
});
